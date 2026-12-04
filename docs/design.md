# Design Notes

## Pipeline

1. **Parse:** strip assembly comments, identify labels/directives, split operands while respecting bracket nesting.
2. **Classify:** map recognized mnemonic families into broad categories.
3. **Analyze:** count instructions, registers, loads/stores, branches, and calls.
4. **Review:** emit simple rule-based hints for patterns worth inspecting.
5. **Export:** serialize the report to JSON and instruction-level CSV.

## Why static analysis?

Static analysis makes it possible to inspect assembly structure without executing code or requiring an ARM machine. It is suitable for learning, code review, and quick source-level comparisons.

## Accuracy boundary

The parser is intentionally lightweight. ARM/AArch64 has a large instruction set and syntax variations. Register roles are estimated from common operand conventions and are not a substitute for a full instruction semantics database. The analyzer should never be used as a correctness proof or precise performance estimator.
