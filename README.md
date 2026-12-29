# ARM Assembly Analyzer

A Python static-analysis toolkit for inspecting common GNU-style AArch64 assembly source files. It parses
assembly text, classifies instructions, estimates register usage, reviews memory and branch patterns, and
exports machine-readable JSON or CSV reports.

> Scope: this is a source-level static analyzer, not an ARM emulator, compiler, disassembler, or cycle-accurate
> performance model. It does not execute instructions.

## Features

- Parse labels, directives, line and block comments, quoted operands, and nested addressing expressions.
- Count instructions and broad instruction categories.
- Estimate register reads and writes, including pair loads/stores, pre/post-index writeback, and exclusive-store status outputs.
- Summarize load/store instructions and memory operands.
- Report direct branch targets that are not defined in the current source file.
- Detect duplicate label definitions and report every conflicting source line.
- Build an intraprocedural basic-block/control-flow approximation with local branch edges.
- Estimate source-order register RAW, WAR and WAW dependencies for hazard-oriented review.
- Generate heuristic code-review hints.
- Export full JSON reports and instruction-level CSV files.
- Run from a command-line interface with unit tests and continuous integration.

## Requirements and installation

- Python 3.10+
- Runtime code uses the Python standard library.

Install the package from the repository root:

    python -m pip install -e .

## Quick start

    git clone https://github.com/theken10/arm-assembly-analyzer.git
    cd arm-assembly-analyzer
    python -m pip install -e .
    arm-analyzer examples/vector_sum.s

Export reports:

    arm-analyzer examples/vector_sum.s --json report.json --csv instructions.csv

Show each recognized instruction:

    arm-analyzer examples/vector_sum.s --show-instructions

Run tests and compile checks:

    python -m unittest discover -s tests -v
    python -m compileall -q src tests

## Example output

The command prints the input path, detected AArch64 profile, instruction and label counts, category frequencies,
memory/control-flow totals, register summaries, dependency counts, basic-block totals, and review hints. Exact values depend on the input assembly.

## Supported syntax

The parser targets common AArch64/GNU assembler conventions:

- // and @ line comments, plus /* ... */ block comments
- labels ending in a colon, including a label followed by an instruction on the same line
- directives beginning with a dot
- comma-separated operands with bracket nesting and quoted-string handling
- common AArch64 general-purpose and vector register names

The parser uses mnemonic families and lightweight operand heuristics. It does not fully implement the ARM ISA
grammar, relocation rules, all assembler aliases, ABI semantics, or precise instruction-level data flow.

## Architecture

    src/arm_analyzer/
      parser.py       assembly line parsing and comment handling
      analysis.py     instruction classification and metric extraction
      dataflow.py     register dependency and control-flow analysis
      hints.py        heuristic review hints
      report.py       JSON and CSV serialization
      cli.py          command-line interface

## Interpretation and limitations

- Register read/write roles and RAW/WAR/WAW dependencies are inferred from common operand conventions and source order; they are not a formal semantics database or path-sensitive hazard model.
- The basic-block graph is a source-level approximation. Calls are assumed to return, and indirect/external branch targets are not resolved.
- A branch target absent from this one source file may be external or supplied by another assembly file.
- Instruction categories are broad reporting groups, not a microarchitecture performance model.
- The tool does not measure runtime, CPI, latency, cache behavior, or actual CPU performance.
- Input should be assembly source text, preferably GNU AArch64 syntax.

## Roadmap

- Add architecture-specific instruction metadata tables.
- Improve operand-role inference with instruction-specific schemas.
- Add control-flow graph visualization.
- Add optional Capstone integration as a separate extra.

## License

MIT. See LICENSE.
