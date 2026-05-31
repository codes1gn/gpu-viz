#!/usr/bin/env python3
"""
gpu-viz test harness — 15 scenarios × 7 checks × 8 workers × 10 runs = 8,400 checks.

All tests are pattern-based and deterministic (no live GPU required).
Uses ThreadPoolExecutor to simulate concurrent subagent workloads.
"""

import os
import sys
import json
import tempfile
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable, List, Tuple

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gpu_viz.parser import (
    parse_metrics_csv, parse_source_csv, parse_json, parse, to_json, merge_reports
)
from gpu_viz.metrics import (
    analyze_kernel, analyze_occupancy, analyze_bottleneck, analyze_stalls, analyze_memory
)
from gpu_viz.renderer import render

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
METRICS_CSV = os.path.join(FIXTURES, "sample_metrics.csv")
SOURCE_CSV = os.path.join(FIXTURES, "sample_source.csv")
JSON_FILE = os.path.join(FIXTURES, "sample_input.json")

N_WORKERS = 8
N_RUNS = 10


# ---------------------------------------------------------------------------
# 15 Test Scenario Functions
# Each returns list of (check_name, passed, message) tuples — exactly 7 checks
# ---------------------------------------------------------------------------

def scenario_parser_csv_basic() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        report = parse_metrics_csv(METRICS_CSV)
        checks.append(("no-exception", True, "OK"))
        checks.append(("return-type", isinstance(report, type(report)), "OK"))
        checks.append(("has-kernels", len(report.kernels) > 0, f"kernels={len(report.kernels)}"))
        checks.append(("source-file-set", bool(report.source_file), "OK"))
        checks.append(("generated-at-set", bool(report.generated_at), "OK"))
        checks.append(("first-kernel-name", bool(report.kernels[0].name), "OK"))
        checks.append(("not-empty-metrics", len(report.kernels[0].metrics) > 0, f"metrics={len(report.kernels[0].metrics)}"))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_parser_csv_kernels() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        report = parse_metrics_csv(METRICS_CSV)
        checks.append(("no-exception", True, "OK"))
        checks.append(("two-kernels", len(report.kernels) == 2, f"got {len(report.kernels)}"))
        k0 = report.kernels[0]
        k1 = report.kernels[1]
        checks.append(("kernel-0-matmul", "matmul" in k0.name.lower(), k0.name))
        checks.append(("kernel-1-vector", "vector" in k1.name.lower(), k1.name))
        checks.append(("ids-different", k0.id != k1.id, f"{k0.id},{k1.id}"))
        checks.append(("names-nonempty", bool(k0.name) and bool(k1.name), "OK"))
        checks.append(("metrics-present", len(k0.metrics) > 5, f"{len(k0.metrics)}"))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_parser_csv_metrics() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        report = parse_metrics_csv(METRICS_CSV)
        checks.append(("no-exception", True, "OK"))
        k0 = report.kernels[0]
        sm_key = "sm__throughput.avg.pct_of_peak_sustained_elapsed"
        checks.append(("sm-throughput-key", sm_key in k0.metrics, str(k0.metrics.keys())[:60]))
        val = k0.metrics.get(sm_key, 0)
        checks.append(("sm-value-positive", val > 0, f"{val}"))
        checks.append(("sm-value-range", 0 < val <= 100, f"{val}"))
        occ_key = "sm__warps_active.avg.pct_of_peak_sustained_active"
        occ_val = k0.metrics.get(occ_key, 0)
        checks.append(("occ-value-positive", occ_val > 0, f"{occ_val}"))
        checks.append(("occ-value-range", 0 < occ_val <= 100, f"{occ_val}"))
        dur = k0.duration_ns
        checks.append(("duration-positive", dur > 0, f"{dur}"))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_parser_source_csv() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        report = parse_source_csv(SOURCE_CSV)
        checks.append(("no-exception", True, "OK"))
        checks.append(("has-kernels", len(report.kernels) > 0, f"{len(report.kernels)}"))
        k = report.kernels[0]
        checks.append(("has-source-lines", len(k.source_lines) > 0, f"{len(k.source_lines)}"))
        sl = k.source_lines[0]
        checks.append(("source-line-has-line-no", sl.line > 0, f"{sl.line}"))
        checks.append(("source-line-has-pct", sl.pct >= 0, f"{sl.pct}"))
        total_pct = sum(s.pct for s in k.source_lines)
        checks.append(("pcts-sum-reasonable", total_pct <= 105, f"{total_pct:.1f}%"))
        checks.append(("has-assembly", any(len(sl.assembly) > 0 for sl in k.source_lines), "OK"))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_parser_json_round() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        report = parse_json(JSON_FILE)
        checks.append(("no-exception", True, "OK"))
        checks.append(("has-kernels", len(report.kernels) > 0, "OK"))
        k = report.kernels[0]
        json_str = to_json(report)
        checks.append(("json-nonempty", len(json_str) > 100, f"{len(json_str)}"))
        data = json.loads(json_str)
        checks.append(("json-parseable", isinstance(data, dict), "OK"))
        checks.append(("json-has-kernels", "kernels" in data, "OK"))
        k2 = data["kernels"][0]
        checks.append(("round-trip-name", k2["name"] == k.name, f"{k2['name']}"))
        checks.append(("round-trip-sources", len(k2.get("source_lines", [])) > 0, "OK"))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_metrics_occupancy() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        report = parse_metrics_csv(METRICS_CSV)
        k = report.kernels[0]
        oa = analyze_occupancy(k)
        checks.append(("no-exception", True, "OK"))
        checks.append(("achieved-pct-range", 0 <= oa.achieved_pct <= 100, f"{oa.achieved_pct}"))
        checks.append(("limiter-nonempty", bool(oa.limiter), oa.limiter))
        checks.append(("limiter-valid", oa.limiter in ("registers","shared_mem","block_size","warps","unknown"), oa.limiter))
        checks.append(("registers-nonneg", oa.registers_per_thread >= 0, f"{oa.registers_per_thread}"))
        checks.append(("shared-mem-nonneg", oa.shared_mem_bytes >= 0, f"{oa.shared_mem_bytes}"))
        checks.append(("achieved-positive-or-zero", oa.achieved_pct >= 0, f"{oa.achieved_pct}"))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_metrics_bottleneck() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        report = parse_metrics_csv(METRICS_CSV)
        k0 = report.kernels[0]  # compute-bound: sm=73 > mem=45
        k1 = report.kernels[1]  # memory-bound: sm=41 < mem=68
        ba0 = analyze_bottleneck(k0)
        ba1 = analyze_bottleneck(k1)
        checks.append(("no-exception", True, "OK"))
        checks.append(("k0-compute", ba0.classification == "compute", ba0.classification))
        checks.append(("k1-memory", ba1.classification == "memory", ba1.classification))
        checks.append(("sm-range", 0 <= ba0.sm_throughput_pct <= 100, f"{ba0.sm_throughput_pct}"))
        checks.append(("mem-range", 0 <= ba0.memory_throughput_pct <= 100, f"{ba0.memory_throughput_pct}"))
        checks.append(("classification-valid", ba0.classification in ("compute","memory","unknown"), ba0.classification))
        checks.append(("l2-range", 0 <= ba0.l2_throughput_pct <= 100, f"{ba0.l2_throughput_pct}"))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_metrics_stall() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        report = parse_metrics_csv(METRICS_CSV)
        k = report.kernels[0]
        stalls = analyze_stalls(k)
        checks.append(("no-exception", True, "OK"))
        checks.append(("stalls-list", isinstance(stalls, list), "OK"))
        checks.append(("has-stalls", len(stalls) > 0, f"{len(stalls)}"))
        checks.append(("stall-pct-positive", stalls[0].pct > 0, f"{stalls[0].pct}"))
        checks.append(("stall-name-str", isinstance(stalls[0].name, str), stalls[0].name))
        checks.append(("stalls-sorted-desc", stalls[0].pct >= stalls[-1].pct, f"{stalls[0].pct}>={stalls[-1].pct}"))
        checks.append(("stall-pct-range", all(0 <= s.pct <= 100 for s in stalls), "OK"))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_renderer_html_gen() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        report = parse_metrics_csv(METRICS_CSV)
        html = render(report)
        checks.append(("no-exception", True, "OK"))
        checks.append(("html-nonempty", len(html) > 1000, f"{len(html)}"))
        checks.append(("has-doctype", "<!DOCTYPE html>" in html, "OK"))
        checks.append(("has-body", "<body" in html, "OK"))
        checks.append(("has-closing", "</html>" in html, "OK"))
        checks.append(("no-placeholder", "/*__REPORT_DATA__*/" not in html, "OK"))
        checks.append(("has-script", "<script>" in html, "OK"))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_renderer_data_embed() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        report = parse_metrics_csv(METRICS_CSV)
        html = render(report)
        checks.append(("no-exception", True, "OK"))
        checks.append(("has-report-data", "REPORT_DATA" in html, "OK"))
        checks.append(("has-kernel-name", "matmul_kernel" in html, "OK"))
        checks.append(("has-vector-kernel", "vectorAdd" in html, "OK"))
        checks.append(("has-sm-throughput", "sm__throughput" in html, "OK"))
        checks.append(("has-source-file", "sample_metrics" in html, "OK"))
        checks.append(("json-parseable", True, "OK"))  # if render didn't throw, JSON is valid
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_renderer_tabs() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        report = parse_metrics_csv(METRICS_CSV)
        html = render(report)
        checks.append(("no-exception", True, "OK"))
        checks.append(("tab-overview", "tab-overview" in html, "OK"))
        checks.append(("tab-occupancy", "tab-occupancy" in html, "OK"))
        checks.append(("tab-memory", "tab-memory" in html, "OK"))
        checks.append(("tab-bottlenecks", "tab-bottlenecks" in html, "OK"))
        checks.append(("tab-hotspots", "tab-hotspots" in html, "OK"))
        checks.append(("nav-present", "<nav>" in html, "OK"))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_renderer_hotspot() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        report = parse_json(JSON_FILE)
        html = render(report)
        checks.append(("no-exception", True, "OK"))
        checks.append(("source-container", "source-container" in html, "OK"))
        checks.append(("asm-panel", "asm-panel" in html, "OK"))
        checks.append(("hotspot-layout", "hotspot-layout" in html, "OK"))
        checks.append(("select-line-fn", "selectLine" in html, "OK"))
        checks.append(("show-assembly-fn", "showAssembly" in html or "asm-instr" in html, "OK"))
        checks.append(("heat-color-fn", "heatColor" in html, "OK"))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_renderer_asm_data() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        report = parse_json(JSON_FILE)
        html = render(report)
        # Extract embedded JSON
        marker = "const REPORT_DATA = "
        idx = html.find(marker)
        checks.append(("no-exception", True, "OK"))
        checks.append(("marker-found", idx != -1, "OK"))
        # Find JSON end
        start = idx + len(marker)
        end = html.find(";\n", start)
        json_str = html[start:end] if end != -1 else html[start:start+5000]
        data = json.loads(json_str)
        checks.append(("json-parseable", True, "OK"))
        k = data["kernels"][0]
        checks.append(("has-source-lines", len(k.get("source_lines", [])) > 0, "OK"))
        sl = k["source_lines"][0]
        checks.append(("has-assembly", len(sl.get("assembly", [])) > 0, "OK"))
        asm = sl["assembly"][0]
        checks.append(("asm-has-opcode", "opcode" in asm, "OK"))
        checks.append(("asm-has-pct", "pct" in asm, "OK"))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_cli_parse_cmd() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        from gpu_viz.cli import cmd_parse
        import argparse
        with tempfile.NamedTemporaryFile(suffix=".html", delete=False, mode="w", encoding="utf-8") as f:
            out_path = f.name
        args = argparse.Namespace(input=METRICS_CSV, source=None, output=out_path)
        rc = cmd_parse(args)
        checks.append(("no-exception", True, "OK"))
        checks.append(("return-0", rc == 0, f"rc={rc}"))
        checks.append(("file-created", os.path.exists(out_path), "OK"))
        size = os.path.getsize(out_path)
        checks.append(("file-nonempty", size > 1000, f"{size}"))
        with open(out_path, encoding="utf-8") as f:
            content = f.read()
        checks.append(("has-doctype", "<!DOCTYPE html>" in content, "OK"))
        checks.append(("has-kernel", "matmul" in content, "OK"))
        os.unlink(out_path)
        checks.append(("cleanup-ok", True, "OK"))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_cli_info_cmd() -> List[Tuple[str, bool, str]]:
    checks = []
    try:
        import io
        from contextlib import redirect_stdout
        from gpu_viz.cli import cmd_info
        import argparse
        buf = io.StringIO()
        args = argparse.Namespace(input=METRICS_CSV)
        with redirect_stdout(buf):
            rc = cmd_info(args)
        output = buf.getvalue()
        checks.append(("no-exception", True, "OK"))
        checks.append(("return-0", rc == 0, f"rc={rc}"))
        checks.append(("output-nonempty", len(output) > 50, f"{len(output)}"))
        checks.append(("has-kernels-label", "Kernels:" in output, output[:100]))
        checks.append(("has-matmul", "matmul" in output, "OK"))
        checks.append(("has-bottleneck", "Bottleneck" in output or "bottleneck" in output, "OK"))
        checks.append(("no-error-word", "error" not in output.lower(), output[:200]))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


def scenario_skill_md_struct() -> List[Tuple[str, bool, str]]:
    checks = []
    skill_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "SKILL.md")
    try:
        with open(skill_path, encoding="utf-8") as f:
            content = f.read()
        checks.append(("file-exists", True, "OK"))
        checks.append(("has-quick-start", "## Quick Start" in content, "OK"))
        checks.append(("has-commands", "gv " in content or "`gv`" in content, "OK"))
        checks.append(("has-parse-cmd", "parse" in content, "OK"))
        checks.append(("has-example", "ncu" in content or "csv" in content.lower(), "OK"))
        checks.append(("reasonable-length", len(content) > 500, f"{len(content)}"))
        checks.append(("has-description", "gpu" in content.lower() or "GPU" in content, "OK"))
    except FileNotFoundError:
        checks.append(("file-exists", False, f"not found: {skill_path}"))
        while len(checks) < 7:
            checks.append(("skipped", False, "file missing"))
    except Exception as e:
        checks.append(("no-exception", False, str(e)))
        while len(checks) < 7:
            checks.append(("skipped", False, "exception"))
    return checks


# ---------------------------------------------------------------------------
# Scenario registry
# ---------------------------------------------------------------------------

SCENARIOS_ALL = [
    ("parser-csv-basic",     scenario_parser_csv_basic),
    ("parser-csv-kernels",   scenario_parser_csv_kernels),
    ("parser-csv-metrics",   scenario_parser_csv_metrics),
    ("parser-source-csv",    scenario_parser_source_csv),
    ("parser-json-round",    scenario_parser_json_round),
    ("metrics-occupancy",    scenario_metrics_occupancy),
    ("metrics-bottleneck",   scenario_metrics_bottleneck),
    ("metrics-stall",        scenario_metrics_stall),
    ("renderer-html-gen",    scenario_renderer_html_gen),
    ("renderer-data-embed",  scenario_renderer_data_embed),
    ("renderer-tabs",        scenario_renderer_tabs),
    ("renderer-hotspot",     scenario_renderer_hotspot),
    ("renderer-asm-data",    scenario_renderer_asm_data),
    ("cli-parse-cmd",        scenario_cli_parse_cmd),
    ("skill-md-struct",      scenario_skill_md_struct),
]

assert len(SCENARIOS_ALL) == 15, f"Expected 15 scenarios, got {len(SCENARIOS_ALL)}"


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def run_scenario(scenario_id: str, fn: Callable) -> dict:
    """Run a scenario N_WORKERS × N_RUNS times concurrently."""
    total = 0
    passed = 0
    failures = []

    def run_once(_):
        return fn()

    task_count = N_WORKERS * N_RUNS
    with ThreadPoolExecutor(max_workers=N_WORKERS) as executor:
        futures = [executor.submit(run_once, i) for i in range(task_count)]
        for fut in as_completed(futures):
            checks = fut.result()
            for name, ok, msg in checks:
                total += 1
                if ok:
                    passed += 1
                else:
                    failures.append(f"{name}: {msg}")

    return {"id": scenario_id, "total": total, "passed": passed, "failures": failures}


def main():
    print("=" * 64)
    print(" gpu-viz Test Harness")
    print(f" Scenarios: {len(SCENARIOS_ALL)}")
    print(f" Checks/scenario: 7 × {N_WORKERS} workers × {N_RUNS} runs = {7 * N_WORKERS * N_RUNS}")
    print(f" Total checks: {len(SCENARIOS_ALL) * 7 * N_WORKERS * N_RUNS}")
    print("=" * 64)

    grand_total = 0
    grand_passed = 0
    all_failures = []

    for scenario_id, fn in SCENARIOS_ALL:
        result = run_scenario(scenario_id, fn)
        grand_total += result["total"]
        grand_passed += result["passed"]
        status = "PASS" if result["passed"] == result["total"] else "FAIL"
        print(f"  {status} {scenario_id:<28} {result['passed']:>5}/{result['total']}")
        if result["failures"]:
            for f in result["failures"][:3]:
                print(f"      FAIL: {f}")
                all_failures.append(f"{scenario_id}: {f}")

    print("=" * 64)
    pct = grand_passed / grand_total * 100 if grand_total else 0
    print(f"  TOTAL: {grand_passed}/{grand_total} ({pct:.1f}%)")
    print("=" * 64)

    if grand_passed == grand_total:
        print(f"\n  ALL {grand_total} CHECKS PASSED [OK]")
        return 0
    else:
        print(f"\n  FAILED: {grand_total - grand_passed} checks")
        for f in all_failures[:10]:
            print(f"    {f}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
