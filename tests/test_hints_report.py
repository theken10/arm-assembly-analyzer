import csv
import json
import tempfile
import unittest
from pathlib import Path
from arm_analyzer.analysis import analyze
from arm_analyzer.hints import generate_hints
from arm_analyzer.parser import parse_text
from arm_analyzer.report import write_json, write_instruction_csv


class HintsReportTests(unittest.TestCase):
    def test_empty_input_hint(self):
        report = analyze(parse_text(""))
        self.assertEqual(generate_hints(report)[0]["code"], "NO_INSTRUCTIONS")

    def test_json_and_csv_exports(self):
        report = analyze(parse_text("ldr w0, [x1]\nret\n"))
        with tempfile.TemporaryDirectory() as tmp:
            json_path = Path(tmp) / "report.json"
            csv_path = Path(tmp) / "instructions.csv"
            write_json(report, json_path)
            write_instruction_csv(report, csv_path)
            self.assertEqual(json.loads(json_path.read_text())["summary"]["instruction_count"], 2)
            with csv_path.open(newline="") as f:
                self.assertEqual(len(list(csv.DictReader(f))), 2)
