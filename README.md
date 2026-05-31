# gpu-viz — GPU Kernel Visualizer

**No dependencies. Fully offline. Zero install on end users.**

Parse NVIDIA Nsight Compute (`ncu`) profiling data and generate interactive HTML reports
with occupancy dashboards, bottleneck analysis, and source-to-assembly heat maps.

[![Tests](https://github.com/codes1gn/gpu-viz/actions/workflows/tests.yml/badge.svg)](https://github.com/codes1gn/gpu-viz/actions)
[![Website](https://img.shields.io/badge/website-live-blue)](https://codes1gn.github.io/gpu-viz)
[![Python](https://img.shields.io/badge/python-3.8+-green.svg)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## What It Does

```
ncu --csv ./your_cuda_app > metrics.csv
gv parse metrics.csv -o report.html
open report.html                        # 🎉 interactive dashboard
```

The report has 5 tabs:

| Tab | What you see |
|-----|-------------|
| Overview | Duration, SM util, memory BW, occupancy cards |
| Occupancy | Achieved vs theoretical gauge, register/shmem limiters |
| Memory | L1/L2/DRAM bandwidth bars, hit rates |
| Bottlenecks | Compute vs memory bound, stall reason ranking |
| 🔥 **Code Hotspots** | Source lines colored by cycles, **click → SASS assembly panel** |

---

## ★ Star Feature: Source-to-Assembly Heat Map

The Code Hotspots tab maps cycle cost directly to your CUDA source:

```bash
ncu --section SourceCounters --csv ./app > source.csv
gv parse metrics.csv --source source.csv -o report.html
```

- Each source line gets a **heat bar** (green → yellow → red)
- **Click any hot line** → SASS assembly panel slides in from the right
- Each assembly instruction shows its own cycle fraction
- Compile with `-lineinfo` for full source-assembly mapping

No external viewer, no IDE plugin, no GPU connection for the report — just open the HTML.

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
# Parse ncu CSV → HTML report
gv parse metrics.csv -o report.html

# With source-level profiling (enables Code Hotspots tab)
gv parse metrics.csv --source source.csv -o report.html

# Quick terminal summary
gv info metrics.csv

# Export to JSON (for downstream tooling)
gv export metrics.csv -o data.json

# Version
gv --version
```

---

## How to Collect ncu Data

```bash
# Standard metrics (Overview / Occupancy / Memory / Bottlenecks)
ncu --csv ./your_app > metrics.csv

# Source-level profiling (Code Hotspots + Assembly)
ncu --section SourceCounters --csv ./your_app > source.csv

# From saved .ncu-rep file
ncu --csv --import report.ncu-rep > metrics.csv
```

Compile your CUDA code with `-lineinfo` for assembly mapping:
```bash
nvcc -lineinfo -O3 -o my_app my_app.cu
```

---

## Report Output

The HTML report is **fully standalone**:
- No CDN dependency
- Works offline on air-gapped GPU clusters
- All CSS, JavaScript, and profiling data embedded inline
- Share as a single `.html` file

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

## Architecture

```
ncu CSV → parser.py → NcuReport
                         └→ metrics.py → KernelAnalysis
                                            └→ renderer.py → report.html
                                                              (inline JS/CSS/data)
```

---

## Skills

Install the SKILL.md for AI agent integration:

```bash
# Cursor
cp SKILL.md ~/.cursor/skills/gpu-viz/SKILL.md

# GitHub Copilot
cp SKILL.md ~/.copilot/skills/gpu-viz/SKILL.md
```

---

## Comparison

| Feature | Nsight Systems GUI | nvprof (deprecated) | **gpu-viz** |
|---------|--------------------|---------------------|-------------|
| Occupancy viz | ✓ | ✗ | ✓ |
| Memory bandwidth | ✓ | Partial | ✓ |
| Source hotspots | ✓ | ✗ | ✓ |
| Assembly hover | ✗ | ✗ | **✓** |
| Standalone HTML | ✗ | ✗ | **✓** |
| No install | ✗ | ✗ | **✓** |
| Offline | ✗ | — | **✓** |

---

## Development

```bash
# Run test harness (8,400 checks)
python tests/run_tests.py

# Install dev mode
pip install -e .
```

---

## License

MIT © codes1gn
