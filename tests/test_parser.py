import unittest

from arm_analyzer.parser import parse_text, split_operands


class ParserTests(unittest.TestCase):
    def test_comments_labels_directives_and_instructions(self):
        parsed = parse_text(".text\nstart:\n  add x0, x1, #2 // comment\n  ret\n")
        self.assertEqual([name for _, name in parsed.labels], ["start"])
        self.assertEqual(len(parsed.directives), 1)
        self.assertEqual(parsed.instructions[0].mnemonic, "add")
        self.assertEqual(parsed.instructions[0].operands, ("x0", "x1", "#2"))

    def test_nested_memory_operand_not_split(self):
        self.assertEqual(
            split_operands("x0, [x1, x2, lsl #2], #4"),
            ("x0", "[x1, x2, lsl #2]", "#4"),
        )

    def test_quoted_comma_is_not_split(self):
        self.assertEqual(
            split_operands('x0, "label,with,commas", [x1, x2]'),
            ("x0", '"label,with,commas"', "[x1, x2]"),
        )

    def test_block_comments(self):
        parsed = parse_text("/* comment\nstill comment */\nmov x0, x1\n")
        self.assertEqual(len(parsed.instructions), 1)

    def test_label_and_instruction_on_same_line(self):
        parsed = parse_text("loop: add x0, x0, #1\n")
        self.assertEqual(parsed.labels, [(1, "loop")])
        self.assertEqual(parsed.instructions[0].mnemonic, "add")
