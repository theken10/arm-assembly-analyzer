import unittest
from arm_analyzer.analysis import analyze
from arm_analyzer.parser import parse_text


class AnalysisTests(unittest.TestCase):
    def test_instruction_and_memory_counts(self):
        parsed = parse_text("ldr w0, [x1]\nstr w0, [x2]\nadd x3, x3, #1\nb.ne loop\nbl worker\n")
        report = analyze(parsed)
        self.assertEqual(report["summary"]["instruction_count"], 5)
        self.assertEqual(report["summary"]["load_count"], 1)
        self.assertEqual(report["summary"]["store_count"], 1)
        self.assertEqual(report["summary"]["branch_count"], 1)
        self.assertEqual(report["summary"]["call_count"], 1)

    def test_register_usage(self):
        report = analyze(parse_text("add x0, x1, x2\n"))
        self.assertIn("x0", report["register_usage"]["writes"])
        self.assertIn("x1", report["register_usage"]["reads"])
