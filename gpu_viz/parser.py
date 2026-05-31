"""
gpu_viz/parser.py — Parse ncu profiling data (CSV and JSON formats).

Supported inputs:
  1. Standard ncu metrics CSV  (`ncu --csv ./app > metrics.csv`)
  2. Source-level profiling CSV (`ncu --section SourceCounters --csv ./app`)
  3. gpu-viz JSON format        (`gv export metrics.csv -o data.json`)

Auto-detects format from file extension and/or header row content.
"""

import csv
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Tuple


@dataclass
class AsmInstr:
    offset: str = ""
    opcode: str = ""
    operands: str = ""
    cycles: int = 0
    pct: float = 0.0


@dataclass
class SourceLine:
    file: str = ""
    line: int = 0
    code: str = ""
    cycles: int = 0
    pct: float = 0.0
    assembly: List[AsmInstr] = field(default_factory=list)


@dataclass
class KernelReport:
    name: str = ""
    id: int = 0
    duration_ns: float = 0.0
    grid: Tuple[int, int, int] = (1, 1, 1)
    block: Tuple[int, int, int] = (1, 1, 1)
    metrics: Dict[str, float] = field(default_factory=dict)
    source_lines: List[SourceLine] = field(default_factory=list)


@dataclass
class NcuReport:
    source_file: str = ""
    generated_at: str = ""
    kernels: List[KernelReport] = field(default_factory=list)

    def get_kernel(self, name: str) -> Optional[KernelReport]:
        for k in self.kernels:
            if k.name == name:
                return k
        return None


# ---------------------------------------------------------------------------
# Format detection
# ---------------------------------------------------------------------------

def _safe_float(value: str) -> float:
    """Parse float, returning 0.0 on failure."""
    try:
        return float(str(value).replace(",", ".").strip())
    except (ValueError, AttributeError):
        return 0.0


def _detect_format(path: str, header: List[str]) -> str:
    """Return 'json', 'metrics_csv', or 'source_csv'."""
    if path.lower().endswith(".json"):
        return "json"
    joined = " ".join(header).lower()
    if "metric name" in joined and "metric value" in joined:
        return "metrics_csv"
    if "source" in joined or "assembly" in joined or "line number" in joined:
        return "source_csv"
    # Fallback: try to treat as metrics CSV
    return "metrics_csv"


# ---------------------------------------------------------------------------
# ncu Metrics CSV parser
# ---------------------------------------------------------------------------

def parse_metrics_csv(path: str) -> NcuReport:
    """Parse standard `ncu --csv` output file."""
    report = NcuReport(source_file=path, generated_at=datetime.now().isoformat())
    kernels: Dict[str, KernelReport] = {}

    with open(path, encoding="utf-8", errors="replace") as fh:
        # Skip BOM / leading non-data lines
        lines = fh.readlines()

    # Find the header row (starts with "ID" or "\"ID\"")
    header_idx = 0
    for i, line in enumerate(lines):
        stripped = line.strip().strip('"')
        if stripped.startswith("ID") or stripped.lower().startswith("id"):
            header_idx = i
            break

    data_lines = lines[header_idx:]
    reader = csv.DictReader(data_lines)

    # Normalize headers (strip quotes and whitespace)
    def _norm(h: str) -> str:
        return h.strip().strip('"').strip()

    for row in reader:
        row = {_norm(k): v.strip().strip('"') for k, v in row.items() if k}

        kernel_name = row.get("Kernel Name", "unknown_kernel")
        if not kernel_name:
            kernel_name = "unknown_kernel"

        if kernel_name not in kernels:
            kid = len(kernels)
            kernels[kernel_name] = KernelReport(name=kernel_name, id=kid)

        k = kernels[kernel_name]

        # Duration
        kt = row.get("Kernel Time", "")
        if kt and k.duration_ns == 0.0:
            k.duration_ns = _safe_float(kt)

        # Metrics
        metric_name = row.get("Metric Name", "")
        metric_value = row.get("Metric Value", "")
        if metric_name and metric_value:
            k.metrics[metric_name] = _safe_float(metric_value)

    report.kernels = list(kernels.values())
    return report


# ---------------------------------------------------------------------------
# ncu Source-Level CSV parser
# ---------------------------------------------------------------------------

def parse_source_csv(path: str) -> NcuReport:
    """Parse ncu source-level profiling CSV (--section SourceCounters)."""
    report = NcuReport(source_file=path, generated_at=datetime.now().isoformat())
    kernels: Dict[str, KernelReport] = {}
    # source_key → {line_no → SourceLine}
    source_map: Dict[str, Dict[int, SourceLine]] = {}

    with open(path, encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()

    # Find header
    header_idx = 0
    for i, line in enumerate(lines):
        low = line.lower()
        if "source" in low or "line" in low or "kernel" in low:
            header_idx = i
            break

    data_lines = lines[header_idx:]
    reader = csv.DictReader(data_lines)

    def _norm(h: str) -> str:
        return h.strip().strip('"').strip().lower()

    for row in reader:
        row = {_norm(k): v.strip().strip('"') for k, v in row.items() if k}

        kernel_name = (row.get("kernel name") or row.get("function") or "unknown_kernel").strip()
        if not kernel_name:
            kernel_name = "unknown_kernel"

        if kernel_name not in kernels:
            kernels[kernel_name] = KernelReport(name=kernel_name, id=len(kernels))
            source_map[kernel_name] = {}

        src_file = row.get("source file", row.get("file", ""))
        line_no_str = row.get("line", row.get("line number", "0"))
        line_no = int(_safe_float(line_no_str))
        source_code = row.get("source", "")
        assembly_text = row.get("assembly", "")
        metric_val = _safe_float(row.get("metric value", row.get("cycles", "0")))

        smap = source_map[kernel_name]
        if line_no not in smap:
            smap[line_no] = SourceLine(
                file=src_file, line=line_no, code=source_code, cycles=0, pct=0.0
            )

        sl = smap[line_no]
        if source_code and not sl.code:
            sl.code = source_code

        if assembly_text:
            parts = assembly_text.split(None, 2)
            instr = AsmInstr(
                offset=parts[0] if len(parts) > 0 else "",
                opcode=parts[1] if len(parts) > 1 else assembly_text,
                operands=parts[2] if len(parts) > 2 else "",
                cycles=int(metric_val),
                pct=0.0,
            )
            sl.assembly.append(instr)
            sl.cycles += int(metric_val)
        else:
            sl.cycles += int(metric_val)

    # Compute pct and finalize
    for kernel_name, smap in source_map.items():
        total = sum(sl.cycles for sl in smap.values()) or 1
        source_lines = sorted(smap.values(), key=lambda s: s.line)
        for sl in source_lines:
            sl.pct = round(sl.cycles / total * 100, 2)
            if sl.assembly:
                asm_total = sum(a.cycles for a in sl.assembly) or 1
                for a in sl.assembly:
                    a.pct = round(a.cycles / asm_total * 100, 2)
        kernels[kernel_name].source_lines = source_lines

    report.kernels = list(kernels.values())
    return report


# ---------------------------------------------------------------------------
# JSON parser
# ---------------------------------------------------------------------------

def parse_json(path: str) -> NcuReport:
    """Parse gpu-viz JSON format."""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)

    report = NcuReport(
        source_file=data.get("source_file", path),
        generated_at=data.get("generated_at", datetime.now().isoformat()),
    )

    for kd in data.get("kernels", []):
        k = KernelReport(
            name=kd.get("name", "unknown"),
            id=kd.get("id", 0),
            duration_ns=kd.get("duration_ns", 0.0),
            grid=tuple(kd.get("grid", [1, 1, 1])),
            block=tuple(kd.get("block", [1, 1, 1])),
            metrics=kd.get("metrics", {}),
        )
        for sld in kd.get("source_lines", []):
            sl = SourceLine(
                file=sld.get("file", ""),
                line=sld.get("line", 0),
                code=sld.get("code", ""),
                cycles=sld.get("cycles", 0),
                pct=sld.get("pct", 0.0),
            )
            for ad in sld.get("assembly", []):
                sl.assembly.append(AsmInstr(
                    offset=ad.get("offset", ""),
                    opcode=ad.get("opcode", ""),
                    operands=ad.get("operands", ""),
                    cycles=ad.get("cycles", 0),
                    pct=ad.get("pct", 0.0),
                ))
            k.source_lines.append(sl)
        report.kernels.append(k)

    return report


# ---------------------------------------------------------------------------
# Merge: metrics + source reports
# ---------------------------------------------------------------------------

def merge_reports(metrics_report: NcuReport, source_report: NcuReport) -> NcuReport:
    """Merge source-level data into a metrics report."""
    result = metrics_report
    for src_kernel in source_report.kernels:
        # Match by name (fuzzy: ncu may truncate kernel names)
        best = None
        for mk in result.kernels:
            if mk.name == src_kernel.name or src_kernel.name in mk.name:
                best = mk
                break
        if best is not None:
            best.source_lines = src_kernel.source_lines
    return result


# ---------------------------------------------------------------------------
# Auto-detect and parse
# ---------------------------------------------------------------------------

def parse(path: str) -> NcuReport:
    """Auto-detect format and parse the given file."""
    if path.lower().endswith(".json"):
        return parse_json(path)

    with open(path, encoding="utf-8", errors="replace") as fh:
        header_line = fh.readline()

    fmt = _detect_format(path, [header_line])
    if fmt == "source_csv":
        return parse_source_csv(path)
    return parse_metrics_csv(path)


# ---------------------------------------------------------------------------
# Export to JSON
# ---------------------------------------------------------------------------

def to_json(report: NcuReport) -> str:
    """Serialize NcuReport to JSON string."""
    def _kernel_dict(k: KernelReport) -> dict:
        return {
            "name": k.name,
            "id": k.id,
            "duration_ns": k.duration_ns,
            "grid": list(k.grid),
            "block": list(k.block),
            "metrics": k.metrics,
            "source_lines": [
                {
                    "file": sl.file,
                    "line": sl.line,
                    "code": sl.code,
                    "cycles": sl.cycles,
                    "pct": sl.pct,
                    "assembly": [
                        {
                            "offset": a.offset,
                            "opcode": a.opcode,
                            "operands": a.operands,
                            "cycles": a.cycles,
                            "pct": a.pct,
                        }
                        for a in sl.assembly
                    ],
                }
                for sl in k.source_lines
            ],
        }

    data = {
        "source_file": report.source_file,
        "generated_at": report.generated_at,
        "kernels": [_kernel_dict(k) for k in report.kernels],
    }
    return json.dumps(data, indent=2, ensure_ascii=False)
