<div align="center">

# &#x1F525; gpu-viz

### GPU Kernel Profiler — Offline, Interactive, Source-to-Assembly

[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-green?logo=python&logoColor=white&style=flat-square)](https://www.python.org)
[![Tests](https://img.shields.io/badge/tests-8%2C400%20passing-brightgreen?style=flat-square)](./tests)
[![Zero deps](https://img.shields.io/badge/deps-zero-orange?style=flat-square)](./requirements.txt)
[![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey?style=flat-square)](LICENSE)

[&#x1F310; Website](https://codes1gn.github.io/gpu-viz) &bull;
[&#x2753; Why](#what-it-does) &bull;
[&#x1F680; Quick Start](#installation) &bull;
[&#x1F4CA; Dashboards](#report-dashboards) &bull;
[&#x2B50; Star Feature](#-star-feature-source-to-assembly-heat-map) &bull;
[&#x1F9EA; Tests](#development)

</div>

---

## What It Does

Parse NVIDIA Nsight Compute (`ncu`) profiling data and generate interactive HTML reports with occupancy dashboards, bottleneck analysis, and source-to-assembly heat maps — no GUI, no GPU connection needed.

```bash
ncu --csv ./your_cuda_app > metrics.csv
gv parse metrics.csv -o report.html
open report.html   # interactive 5-tab dashboard
```

| Tab | What you see |
|-----|-------------|
| **Overview** | Duration, SM utilization, memory BW, occupancy cards |
| **Occupancy** | Achieved vs theoretical gauge, register/shmem limiters |
| **Memory** | L1/L2/DRAM bandwidth bars, hit rates |
| **Bottlenecks** | Compute vs memory bound, stall reason ranking |
| **&#x1F525; Code Hotspots** | Source lines colored by cycles — click to see SASS assembly |

---

## &#x2B50; Star Feature: Source-to-Assembly Heat Map

The Code Hotspots tab maps cycle cost **directly to your CUDA source**:

```bash
ncu --section SourceCounters --csv ./app > source.csv
gv parse metrics.csv --source source.csv -o report.html
```

- Each source line gets a **heat bar** (green → yellow → red)
- **Click any hot line** → SASS assembly panel slides in from the right
- Each instruction shows its own cycle fraction
- Compile with `-lineinfo` for full source-assembly mapping
- No external viewer, no IDE plugin, no GPU needed for the report

---

## Installation

```bash
git clone https://github.com/codes1gn/gpu-viz
cd gpu-viz
pip install -e .
```

Python 3.8+, stdlib only — no extra packages needed.

---

## Usage

```bash
# Parse ncu CSV → interactive HTML report
gv parse metrics.csv -o report.html

# With source-level profiling (enables Code Hotspots tab)
gv parse metrics.csv --source source.csv -o report.html

# Quick terminal summary
gv info metrics.csv

# Export to JSON for downstream tooling
gv export metrics.csv -o data.json
```

### How to Collect ncu Data

```bash
# Standard metrics (Overview / Occupancy / Memory / Bottlenecks)
ncu --csv ./your_app > metrics.csv

# Source-level profiling (Code Hotspots + Assembly panel)
ncu --section SourceCounters --csv ./your_app > source.csv
```

Compile with `-lineinfo` for assembly mapping:
```bash
nvcc -lineinfo -O3 -o my_app my_app.cu
```

---

## Supported Metrics

| Category | Metrics |
|----------|---------|
| Occupancy | Achieved %, theoretical warps, register pressure, shared memory |
| Compute | SM throughput %, FP32/FP64 throughput |
| Memory | L1/L2/DRAM bandwidth %, hit rates, load/store efficiency |
| Stalls | Memory dependency, math throttle, not selected, barrier, membar |
| Source | Per-line cycle counts, SASS opcode + operands + cycles |

---

## vs. Other Tools

| Feature | Nsight Systems GUI | nvprof (deprecated) | **gpu-viz** |
|---------|--------------------|---------------------|:-----------:|
| Occupancy visualization | ✓ | ✗ | ✅ |
| Memory bandwidth | ✓ | Partial | ✅ |
| Source hotspots | ✓ | ✗ | ✅ |
| Assembly hover/click | ✗ | ✗ | **✅** |
| Standalone HTML | ✗ | ✗ | **✅** |
| No install required | ✗ | ✗ | **✅** |
| Works fully offline | ✗ | — | **✅** |
| Share as single file | ✗ | ✗ | **✅** |

---

## Architecture

```
ncu CSV → parser.py → NcuReport
               └→ metrics.py → KernelAnalysis
                                  └→ renderer.py → report.html
                                                    (inline JS/CSS/data)
```

---

## For AI Agents (Cursor / GitHub Copilot)

```bash
# Cursor
cp SKILL.md ~/.cursor/skills/gpu-viz/SKILL.md

# GitHub Copilot
cp SKILL.md ~/.copilot/skills/gpu-viz/SKILL.md
```

---

## Testing

```bash
python tests/run_tests.py --workers 8 --runs 10
```

```
15 scenarios × 7 checks × 8 workers × 10 runs = 8,400 checks
Pass rate: 100.0% ✅
```

---

## License

MIT © [codes1gn](https://github.com/codes1gn)

---

<div align="center">
  <sub>8,400/8,400 checks passing &bull; zero dependencies &bull; fully offline &bull; standalone HTML output</sub>
</div>
