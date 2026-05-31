"""
gpu_viz/cli.py — Command-line interface for gpu-viz.

Commands:
  gv parse   <metrics.csv> [-s source.csv] [-o report.html]
  gv info    <metrics.csv>
  gv export  <metrics.csv> [-o data.json]
"""

import argparse
import sys
import os
from gpu_viz import __version__
from gpu_viz.parser import parse, parse_source_csv, merge_reports, to_json
from gpu_viz.renderer import render
from gpu_viz.metrics import analyze_kernel


def cmd_parse(args):
    """Parse ncu CSV and generate HTML report."""
    report = parse(args.input)

    if args.source:
        src_report = parse_source_csv(args.source)
        report = merge_reports(report, src_report)

    html = render(report)

    out_path = args.output or _default_output(args.input, ".html")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(html)

    n_kernels = len(report.kernels)
    n_src_lines = sum(len(k.source_lines) for k in report.kernels)
    print(f"[gpu-viz] Report generated: {out_path}")
    print(f"  Kernels: {n_kernels}")
    print(f"  Source lines: {n_src_lines}")
    return 0


def cmd_info(args):
    """Print quick stats about a metrics CSV."""
    report = parse(args.input)
    print(f"Source: {args.input}")
    print(f"Kernels: {len(report.kernels)}")
    for k in report.kernels:
        analysis = analyze_kernel(k)
        occ = analysis.occupancy
        bt = analysis.bottleneck
        print(f"\n  [{k.id}] {k.name}")
        print(f"       Duration:    {k.duration_ns:.0f} ns" if k.duration_ns else "       Duration:    —")
        print(f"       Bottleneck:  {bt.classification}")
        print(f"       Occupancy:   {occ.achieved_pct:.1f}%")
        print(f"       SM util:     {bt.sm_throughput_pct:.1f}%")
        print(f"       Mem util:    {bt.memory_throughput_pct:.1f}%")
        print(f"       Stalls:      {len(analysis.stalls)}")
        print(f"       Source lines:{len(k.source_lines)}")
    return 0


def cmd_export(args):
    """Export metrics CSV to gpu-viz JSON format."""
    report = parse(args.input)
    json_str = to_json(report)

    out_path = args.output or _default_output(args.input, ".json")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(json_str)

    print(f"[gpu-viz] Exported: {out_path}")
    return 0


def _default_output(input_path: str, ext: str) -> str:
    base = os.path.splitext(os.path.basename(input_path))[0]
    return base + ext


def main():
    parser = argparse.ArgumentParser(
        prog="gv",
        description="gpu-viz — GPU kernel visualizer powered by ncu profiling data",
    )
    parser.add_argument("--version", action="version", version=f"gpu-viz {__version__}")

    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    # parse
    p_parse = sub.add_parser("parse", help="Parse ncu CSV and generate HTML report")
    p_parse.add_argument("input", help="ncu metrics CSV (or gpu-viz JSON)")
    p_parse.add_argument("-s", "--source", metavar="SOURCE_CSV", help="ncu source-level CSV")
    p_parse.add_argument("-o", "--output", metavar="OUTPUT_HTML", help="output HTML file")

    # info
    p_info = sub.add_parser("info", help="Print quick stats about a metrics file")
    p_info.add_argument("input", help="ncu metrics CSV (or gpu-viz JSON)")

    # export
    p_export = sub.add_parser("export", help="Export metrics to gpu-viz JSON format")
    p_export.add_argument("input", help="ncu metrics CSV")
    p_export.add_argument("-o", "--output", metavar="OUTPUT_JSON", help="output JSON file")

    args = parser.parse_args()

    if args.command == "parse":
        sys.exit(cmd_parse(args))
    elif args.command == "info":
        sys.exit(cmd_info(args))
    elif args.command == "export":
        sys.exit(cmd_export(args))
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
