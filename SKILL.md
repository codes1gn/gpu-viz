# gpu-viz — GPU Kernel Visualizer Skill

A skill for Cursor and GitHub Copilot agents to parse NVIDIA Nsight Compute (`ncu`)
profiling data and generate interactive HTML reports with occupancy dashboards,
bottleneck analysis, and source-to-assembly heat maps.

## Quick Start

```bash
# Install
pip install -e /path/to/gpu-viz

# Generate report from ncu CSV export
ncu --csv ./your_cuda_app > metrics.csv
gv parse metrics.csv -o report.html
open report.html

# With source-level profiling (enables Code Hotspots tab)
ncu --section SourceCounters --csv ./your_cuda_app > source.csv
gv parse metrics.csv --source source.csv -o report.html

# Quick stats in terminal
gv info metrics.csv

# Export to JSON
gv export metrics.csv -o data.json
```

## Commands

| Command | Description |
|---------|-------------|
| `gv parse <file.csv> [-s source.csv] [-o report.html]` | Generate interactive HTML report |
| `gv info <file.csv>` | Print bottleneck classification and key metrics |
| `gv export <file.csv> [-o data.json]` | Export to gpu-viz JSON format |
| `gv --version` | Show version |

## Report Tabs

The generated HTML report has 5 interactive tabs:

| Tab | Content |
|-----|---------|
| **Overview** | Duration, SM util, memory BW, occupancy cards |
| **Occupancy** | Achieved vs theoretical gauge, limiter analysis |
| **Memory** | L1/L2/DRAM bandwidth bars, hit rates |
| **Bottlenecks** | Compute vs memory bound badge, stall reasons |
| **🔥 Code Hotspots** | Source lines colored by cycle cost, click → SASS assembly panel |

## Star Feature: Code Hotspots + Assembly

The Code Hotspots tab maps cycle cost to your CUDA source code:

1. Run ncu with `--section SourceCounters` to collect per-line metrics
2. Lines are colored green → yellow → red by fraction of kernel cycles
3. **Click any hot line** → SASS assembly floats up in a side panel
4. Each assembly instruction shows its own cycle fraction

Requirements: compile CUDA code with `-lineinfo` for source-to-assembly mapping.

## Input Formats

| Format | How to generate |
|--------|----------------|
| `ncu --csv` output | `ncu --csv ./app > metrics.csv` |
| ncu re-export | `ncu --csv --import report.ncu-rep` |
| Source-level CSV | `ncu --section SourceCounters --csv ./app` |
| gpu-viz JSON | `gv export metrics.csv -o data.json` |

## Workflow Example (Agent)

When a user asks to profile a CUDA kernel:

```bash
# Step 1: collect ncu data
ncu --csv --section SourceCounters ./build/my_app > profile.csv

# Step 2: generate report
gv parse profile.csv -o report.html

# Step 3: quick summary
gv info profile.csv
```

Then open `report.html` in a browser. The Bottlenecks tab reveals whether the
kernel is compute-bound or memory-bound. The Code Hotspots tab shows which source
lines consume the most cycles, with SASS assembly on click.

## Output

The HTML report is **fully standalone** — no internet connection required. All CSS,
JavaScript, and profiling data are embedded inline. Share the single `.html` file.

## Key Metrics Extracted

- **Occupancy**: `sm__warps_active` (achieved), `launch__occupancy_theoretical_warps_per_scheduler`
- **Throughput**: `sm__throughput`, `gpu__compute_memory_throughput`
- **Memory**: `l1tex__t_sector_hit_rate`, `lts__t_sector_hit_rate`, `dram__throughput`
- **Stalls**: `smsp__warp_issue_stall_*` (memory, math, not-selected, barrier)
