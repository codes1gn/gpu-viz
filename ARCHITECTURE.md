# ARCHITECTURE: gpu-viz

## Component Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                          gv CLI                                 │
│                      (gpu_viz/cli.py)                           │
│                                                                 │
│  gv parse <csv> [-s source.csv] [-o report.html]               │
│  gv info  <csv>                                                 │
│  gv export <csv> [-o data.json]                                 │
└───────────────────────┬─────────────────────────────────────────┘
                        │
            ┌───────────▼──────────┐
            │      Parser          │
            │  (gpu_viz/parser.py) │
            │                      │
            │ parse_metrics_csv()  │
            │ parse_source_csv()   │
            │ parse_json()         │
            │ → NcuReport          │
            └───────────┬──────────┘
                        │  NcuReport object
            ┌───────────▼──────────┐
            │      Metrics         │
            │ (gpu_viz/metrics.py) │
            │                      │
            │ classify_bottleneck()│
            │ calc_occupancy()     │
            │ rank_stalls()        │
            │ → enriched KernelRpt │
            └───────────┬──────────┘
                        │  enriched NcuReport
            ┌───────────▼──────────┐
            │      Renderer        │
            │(gpu_viz/renderer.py) │
            │                      │
            │ render(report) → str │
            │ embed JSON in HTML   │
            │ inline all CSS/JS    │
            └───────────┬──────────┘
                        │  HTML string
                 [output file / stdout]
```

---

## Data Flow

### Input Path 1: Standard ncu Metrics CSV
```
ncu --csv ./app > metrics.csv
gv parse metrics.csv -o report.html
```
Columns: `ID, Process ID, Process Name, Host Name, Kernel Name, Kernel Time,
          Context, Stream, Section Name, Metric Name, Metric Unit, Metric Value`

Parser groups rows by `Kernel Name`, pivots `Metric Name → Metric Value` into a dict.

### Input Path 2: With Source-Level Profiling
```
ncu --section SourceCounters --csv ./app > source.csv
gv parse metrics.csv --source source.csv -o report.html
```
Source CSV columns: variable by ncu version. Parser auto-detects format.
Key columns sought: source file, line number, cycle count, assembly opcode.

### Input Path 3: JSON (gv internal format)
```
gv export metrics.csv -o data.json
gv parse data.json -o report.html
```

---

## Module Specifications

### `gpu_viz/parser.py`

```python
class NcuReport:
    source_file: str
    generated_at: str
    kernels: list[KernelReport]

class KernelReport:
    name: str
    id: int
    duration_ns: float
    grid: tuple[int,int,int]
    block: tuple[int,int,int]
    metrics: dict[str, float]
    source_lines: list[SourceLine]

class SourceLine:
    file: str
    line: int
    code: str
    cycles: int
    pct: float              # cycles / total_cycles * 100
    assembly: list[AsmInstr]

class AsmInstr:
    offset: str
    opcode: str
    operands: str
    cycles: int
    pct: float
```

Detection logic:
1. If JSON extension or `{"kernels":` in first bytes → `parse_json()`
2. If CSV: check column names in header row
   - Has "Metric Name" column → `parse_metrics_csv()`
   - Has "Source" or "Line" column → `parse_source_csv()`

### `gpu_viz/metrics.py`

Known ncu metric names mapped to semantic categories:

```python
OCCUPANCY_METRICS = {
    "sm__warps_active.avg.pct_of_peak_sustained_active": "achieved_occupancy",
    "launch__occupancy_theoretical_warps_per_scheduler": "theoretical_warps",
    "launch__registers_per_thread": "registers_per_thread",
    "launch__shared_mem_per_block_static": "shared_mem_bytes",
}

THROUGHPUT_METRICS = {
    "sm__throughput.avg.pct_of_peak_sustained_elapsed": "sm_throughput_pct",
    "gpu__compute_memory_throughput.avg.pct_of_peak_sustained_elapsed": "memory_throughput_pct",
    "l1tex__throughput.avg.pct_of_peak_sustained_elapsed": "l1_throughput_pct",
    "lts__throughput.avg.pct_of_peak_sustained_elapsed": "l2_throughput_pct",
    "dram__throughput.avg.pct_of_peak_sustained_elapsed": "dram_throughput_pct",
}

STALL_METRICS = {
    "smsp__warp_issue_stall_long_scoreboard_per_warp_active.avg.pct_of_peak_sustained_active": "stall_memory",
    "smsp__warp_issue_stall_math_throttle_per_warp_active.avg.pct_of_peak_sustained_active": "stall_math",
    "smsp__warp_issue_stall_not_selected_per_warp_active.avg.pct_of_peak_sustained_active": "stall_not_selected",
    "smsp__warp_issue_stall_barrier_per_warp_active.avg.pct_of_peak_sustained_active": "stall_barrier",
    "smsp__warp_issue_stall_membar_per_warp_active.avg.pct_of_peak_sustained_active": "stall_membar",
}
```

`classify_bottleneck(kernel)` returns:
- `"compute"` if `sm_throughput_pct > memory_throughput_pct`
- `"memory"` if `memory_throughput_pct >= sm_throughput_pct`
- `"unknown"` if neither metric available

### `gpu_viz/renderer.py`

Generates a standalone HTML file. Key design:
1. JSON `report_data` embedded as `<script>const REPORT_DATA = {...};</script>`
2. All CSS inline in `<style>` block (~4KB)
3. All JS inline in `<script>` block (~12KB)
4. No CDN dependencies — works fully offline

HTML structure:
```html
<header>          ← title, kernel dropdown, duration badge
<nav>             ← 5 tabs: Overview / Occupancy / Memory / Bottlenecks / Hotspots
<div#tab-overview>   ← 4 metric cards
<div#tab-occupancy>  ← occupancy gauge + limiter bars
<div#tab-memory>     ← L1/L2/DRAM bandwidth bars
<div#tab-bottlenecks>← stall pie + compute/memory comparison
<div#tab-hotspots>   ← ★ source panel + assembly panel
```

JS rendering pattern (all charts redraw on kernel selection):
```javascript
function renderAll(kernelName) {
    const k = DATA.kernels.find(k => k.name === kernelName);
    renderOverview(k);
    renderOccupancy(k);
    renderMemory(k);
    renderBottlenecks(k);
    renderHotspots(k);
}
```

**Assembly panel interaction:**
- Source line clicked → `showAssembly(line)` called
- Panel slides in from right (CSS transition `transform: translateX`)
- Panel contains: source code header, then each AsmInstr row
- Each row: heat bar (colored background width = pct) + opcode + operands + pct%
- Click anywhere outside panel → panel hides

**Heat color scale:**
```javascript
function heatColor(pct) {
    // 0% → green (#00c853), 50% → yellow (#ffd600), 100% → red (#f44336)
    if (pct < 50) return interpolate('#00c853', '#ffd600', pct / 50);
    return interpolate('#ffd600', '#f44336', (pct - 50) / 50);
}
```

**Graceful degradation:**
- No source_lines → hotspot tab shows "Run with --section SourceCounters" message
- No assembly in line → click shows just the source context, no asm rows
- Missing metrics → card shows "—" instead of value

---

## Test Architecture

**Strategy:** Pattern-based, no live GPU. All tests read fixture files and check
output patterns. ThreadPoolExecutor simulates concurrent subagent loads.

**Fixture files:**
- `tests/fixtures/sample_metrics.csv` — 2 kernels, 30 metrics each
- `tests/fixtures/sample_source.csv` — source-level for kernel 1, 5 lines + asm
- `tests/fixtures/sample_input.json` — gv JSON format (for round-trip test)

**15 Scenarios:**
| # | ID | What it validates |
|---|----|-------------------|
| 1 | `parser-csv-basic` | CSV loads without exception |
| 2 | `parser-csv-kernels` | Both kernels extracted |
| 3 | `parser-csv-metrics` | Specific metric values correct |
| 4 | `parser-source-csv` | Source lines extracted |
| 5 | `parser-json-round` | JSON export then re-parse is lossless |
| 6 | `metrics-occupancy` | Occupancy metrics mapped correctly |
| 7 | `metrics-bottleneck` | Bottleneck classification correct |
| 8 | `metrics-stall` | Stall reasons extracted and ranked |
| 9 | `renderer-html-gen` | HTML string non-empty, has DOCTYPE |
| 10 | `renderer-data-embed` | REPORT_DATA JSON embedded in HTML |
| 11 | `renderer-tabs` | All 5 tab IDs present in HTML |
| 12 | `renderer-hotspot` | source-container div present |
| 13 | `renderer-asm-data` | Assembly data embedded in JSON |
| 14 | `cli-parse-cmd` | `gv parse` produces .html output file |
| 15 | `skill-md-struct` | SKILL.md has required sections |

**Check formula per scenario (7 checks):**
1. No exception raised
2. Return type correct
3. Key field present
4. Key value in expected range
5. Output non-empty
6. No "error" keyword in output
7. Scenario-specific assertion

**Totals:** 15 × 7 × 8 workers × 10 runs = **8,400 checks**

---

## Incubation Pipeline

```
PRD.md ──► self-review ×3 ──► ARCHITECTURE.md
    ──► source code ──► test fixtures ──► run_tests.py
    ──► SKILL.md ──► README.md ──► docs/index.html
    ──► git init ──► GitHub repo create ──► push
    ──► memory entry saved
```

---

## Design Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Standalone HTML | Yes | Offline GPU clusters, air-gapped CI |
| No framework | Vanilla JS | Zero install on end user |
| SVG charts | JS-rendered from data | Responds to kernel dropdown |
| Assembly panel | Slide-in overlay | Doesn't disrupt source view layout |
| ncu CSV as primary | Yes | Available in all ncu versions |
| Heat color | green→yellow→red | Matches "hot = bad" mental model |
| Python package | stdlib only | pip install works on all platforms |
| Test harness | ThreadPoolExecutor | Simulates concurrent AI agent workloads |
