# ARM Assembly Analyzer

A Python-based static analysis toolkit for inspecting ARM/AArch64-style assembly source files. It parses assembly text, classifies instructions, analyzes register usage and memory access patterns, identifies branch instructions, and produces actionable heuristic reports in JSON or CSV.

> **Scope:** This is a static analyzer, not an ARM emulator, compiler, disassembler, or cycle-accurate performance model. It analyzes source text and does not execute machine instructions.

## Features

- Parse common GNU-style ARM/AArch64 assembly syntax, labels, comments, directives, and instruction operands.
- Instruction frequency and category summaries.
- General-purpose register read/write usage estimates.
- Load/store and addressing-mode summaries.
- Conditional/unconditional branch and call analysis.
- Heuristic code-review hints for common patterns.
- JSON and CSV report export.
- Command-line interface with readable terminal summary.
- Unit tests and GitHub Actions workflow.

## Requirements

- Python 3.10+
- Runtime dependencies: Python standard library only

## Quick start

```bash
git clone https://github.com/theken10/arm-assembly-analyzer.git
cd arm-assembly-analyzer
python -m arm_analyzer examples/vector_sum.s
```

Export reports:

```bash
python -m arm_analyzer examples/vector_sum.s --json report.json --csv instructions.csv
```

Show all recognized instructions:

```bash
python -m arm_analyzer examples/vector_sum.s --show-instructions
```

Run tests:

```bash
python -m unittest discover -s tests -v
```

## Example output

```text
ARM Assembly Analyzer
File: examples/vector_sum.s
Architecture profile: aarch64
Instructions: 12
Labels: 2
Instruction categories:
  data_processing : 5
  memory          : 3
  branch          : 2
  compare         : 1
  other           : 1
```

Exact output depends on the example and analyzer version.

## Supported syntax

The parser targets common AArch64/GNU assembly conventions:
- `//` and `@` comments, plus `/* ... */` block comments
- labels ending in `:`
- directives beginning with `.`
- comma-separated operands with bracket nesting
- common AArch64 register names (`x0`-`x30`, `w0`-`w30`, `sp`, `xzr`, `wzr`, `v0`-`v31`, `q0`-`q31`, etc.)

It uses mnemonic families and lightweight operand heuristics. It does not fully implement the ARM ISA grammar, aliases, relocation rules, ABI semantics, or precise data-flow analysis.

## Architecture

```text
src/arm_analyzer/
  parser.py       Assembly line parsing and comment handling
  analysis.py     Instruction classification and metric extraction
  hints.py        Heuristic review hints
  report.py       JSON and CSV serialization
  cli.py          Command-line interface
```

## Interpretation and limitations

- Register read/write roles are inferred heuristically from mnemonic families and operand positions. They are useful for exploration, not formal verification.
- Branch targets are extracted from textual operands; indirect branches may not have a named label.
- Instruction categories are broad reporting groups, not a microarchitecture performance model.
- The tool does not measure runtime, CPI, latency, cache behavior, or actual CPU performance.
- Input should be assembly source text, preferably GNU assembler syntax.

## Roadmap

- Add architecture-specific instruction metadata tables.
- Improve operand-role inference with instruction-specific schemas.
- Add control-flow graph visualization.
- Add optional Capstone integration as a separate extra.

## License

MIT. See `LICENSE`.
