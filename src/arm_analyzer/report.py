"""Report serialization helpers."""

import csv
import json
from pathlib import Path
from typing import Any


def write_json(report: dict[str, Any], path: str | Path) -> None:
    Path(path).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def write_instruction_csv(report: dict[str, Any], path: str | Path) -> None:
    fields = ["line_number", "mnemonic", "category", "operands", "source"]
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for ins in report["instructions"]:
            writer.writerow({
                "line_number": ins["line_number"],
                "mnemonic": ins["mnemonic"],
                "category": __import__("arm_analyzer.analysis", fromlist=["category"]).category(ins["mnemonic"]),
                "operands": ", ".join(ins["operands"]),
                "source": ins["source"],
            })
