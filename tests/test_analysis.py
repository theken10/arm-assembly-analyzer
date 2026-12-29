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

    def test_pair_load_store_and_writeback_roles(self):
        source = (
            "ldp x0, x1, [x2]\n"
            "stp x0, x1, [x2, #16]!\n"
            "stxr w3, x4, [x5]\n"
        )
        report = analyze(parse_text(source))
        reads = report["register_usage"]["reads"]
        writes = report["register_usage"]["writes"]

        self.assertEqual(writes["x0"], 1)
        self.assertEqual(writes["x1"], 1)
        self.assertIn("x2", reads)
        self.assertGreaterEqual(writes["x2"], 1)  # pre-indexed store updates its base
        self.assertEqual(writes["w3"], 1)          # exclusive-store status result
        self.assertIn("x4", reads)
        self.assertIn("x5", reads)

    def test_return_uses_implicit_link_register(self):
        report = analyze(parse_text("ret\n"))
        self.assertEqual(report["register_usage"]["reads"]["x30"], 1)

    def test_unknown_direct_branch_target_is_reported(self):
        source = "b loop\nloop: cbz x0, missing_label\nbr x1\n"
        report = analyze(parse_text(source))
        self.assertEqual(
            report["unresolved_branch_targets"],
            [{"line": 2, "mnemonic": "cbz", "target": "missing_label"}],
        )


    def test_register_dependency_edges(self):
        source = "ldr x0, [x1]\nadd x2, x0, x3\nstr x2, [x1]\n"
        report = analyze(parse_text(source))
        dependencies = report["register_dependencies"]
        self.assertGreaterEqual(dependencies["counts"]["RAW"], 2)
        self.assertTrue(any(edge["register"] == "x0" and edge["type"] == "RAW"
                            for edge in dependencies["edges"]))

    def test_duplicate_labels_are_reported_with_all_lines(self):
        source = "entry: mov x0, #1\\nloop: add x0, x0, #1\\nloop: sub x0, x0, #1\\n"
        report = analyze(parse_text(source))
        self.assertEqual(report["summary"]["duplicate_label_count"], 1)
        self.assertEqual(report["duplicate_labels"], [{"name": "loop", "lines": [2, 3]}])

    def test_basic_block_control_flow(self):
        source = "loop: add x0, x0, #1\ncbz x0, done\nb loop\ndone: ret\n"
        cfg = analyze(parse_text(source))["control_flow"]
        self.assertGreaterEqual(cfg["block_count"], 3)
        self.assertTrue(any(edge["kind"] == "taken" for edge in cfg["edges"]))
        self.assertTrue(any(edge["kind"] == "branch" for edge in cfg["edges"]))
