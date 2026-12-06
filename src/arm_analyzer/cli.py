"""Command-line interface."""

import argparse
from collections import Counter
from pathlib import Path
from typing import Sequence

from .analysis import analyze
from .hints import generate_hints
from .parser import parse_file
from .report import write_instruction_csv, write_json


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="arm-analyzer",
        description="Statically analyze common ARM/AArch64 assembly source files.",
    )
    parser.add_argument("file", help="path to assembly source file")
    parser.add_argument("--json", dest="json_path", help="write complete analysis report as JSON")
    parser.add_argument("--csv", dest="csv_path", help="write instruction-level CSV report")
    parser.add_argument("--show-instructions", action="store_true", help="print each recognized instruction")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    path = Path(args.file)
    if not path.is_file():
        print(f"Error: input file not found: {path}")
        return 2
    try:
        parsed = parse_file(path)
        report = analyze(parsed)
        hints = generate_hints(report)
    except (OSError, UnicodeError) as exc:
        print(f"Error reading input: {exc}")
        return 2

    summary = report["summary"]
    print("ARM Assembly Analyzer")
    print(f"File: {path}")
    print(f"Architecture profile: {report['architecture_profile']}")
    print(f"Instructions: {summary['instruction_count']}")
    print(f"Labels: {summary['label_count']} | Directives: {summary['directive_count']}")
    print(f"Unique mnemonics: {summary['unique_mnemonics']}")
    print("\nInstruction categories:")
    for name, count in report["category_frequency"].items():
        print(f"  {name:18} {count}")
    print("\nMemory and control flow:")
    print(f"  Loads: {summary['load_count']} | Stores: {summary['store_count']}")
    print(f"  Branches: {summary['branch_count']} | Calls: {summary['call_count']}")
    print(
        "  Distinct registers read/written: "
        f"{summary['unique_registers_read']}/{summary['unique_registers_written']}"
    )
    print(f"  Direct branch targets not defined in file: {len(report['unresolved_branch_targets'])}")
    deps = report["register_dependencies"]["counts"]
    print(f"  Register dependencies (RAW/WAR/WAW): {deps['RAW']}/{deps['WAR']}/{deps['WAW']}")
    print(f"  Basic blocks / CFG edges: {report['control_flow']['block_count']} / {report['control_flow']['edge_count']}")
    print("\nMost-used registers:")
    reads = Counter(report["register_usage"]["reads"])
    writes = Counter(report["register_usage"]["writes"])
    for reg, count in (reads + writes).most_common(8):
        print(f"  {reg:5} reads={reads[reg]:<3} writes={writes[reg]}")
    print("\nReview hints:")
    for hint in hints:
        print(f"  [{hint['severity'].upper()}] {hint['message']}")
    if args.show_instructions:
        print("\nRecognized instructions:")
        for ins in report["instructions"]:
            print(f"  {ins['line_number']:>4}: {ins['mnemonic']} {', '.join(ins['operands'])}")
    if args.json_path:
        report["review_hints"] = hints
        write_json(report, args.json_path)
        print(f"\nJSON report written: {args.json_path}")
    if args.csv_path:
        write_instruction_csv(report, args.csv_path)
        print(f"CSV report written: {args.csv_path}")
    return 0
