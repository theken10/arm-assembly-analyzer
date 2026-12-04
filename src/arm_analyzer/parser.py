"""Parser for common GNU-style ARM/AArch64 assembly source."""

from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import re


@dataclass(frozen=True)
class Instruction:
    line_number: int
    mnemonic: str
    operands: tuple[str, ...]
    source: str


@dataclass
class ParsedAssembly:
    instructions: list[Instruction]
    labels: list[tuple[int, str]]
    directives: list[tuple[int, str]]
    source_path: str | None = None


def strip_comments(line: str, in_block: bool = False) -> tuple[str, bool]:
    """Remove //, @ and /* */ comments while preserving quoted strings."""
    out = []
    i = 0
    quote = None
    while i < len(line):
        if in_block:
            end = line.find("*/", i)
            if end == -1:
                return "".join(out), True
            i = end + 2
            in_block = False
            continue
        ch = line[i]
        if quote:
            out.append(ch)
            if ch == quote and (i == 0 or line[i - 1] != "\\"):
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            out.append(ch)
            i += 1
            continue
        if line.startswith("/*", i):
            in_block = True
            i += 2
            continue
        if line.startswith("//", i) or ch == "@":
            break
        out.append(ch)
        i += 1
    return "".join(out), in_block


def split_operands(text: str) -> tuple[str, ...]:
    """Split operands on commas outside brackets/braces/parentheses."""
    if not text.strip():
        return ()
    result, current = [], []
    depth = 0
    for ch in text:
        if ch in "[{(":
            depth += 1
        elif ch in "]})":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            value = "".join(current).strip()
            if value:
                result.append(value)
            current = []
        else:
            current.append(ch)
    value = "".join(current).strip()
    if value:
        result.append(value)
    return tuple(result)


def parse_text(text: str, source_path: str | None = None) -> ParsedAssembly:
    instructions, labels, directives = [], [], []
    in_block = False
    for number, raw in enumerate(text.splitlines(), start=1):
        line, in_block = strip_comments(raw, in_block)
        line = line.strip()
        if not line:
            continue
        label_match = re.match(r"^([A-Za-z_.$][\w.$]*):(?:\s*(.*))?$", line)
        if label_match:
            labels.append((number, label_match.group(1)))
            line = (label_match.group(2) or "").strip()
            if not line:
                continue
        if line.startswith("."):
            directives.append((number, line))
            continue
        match = re.match(r"^([A-Za-z][A-Za-z0-9_.]*)(?:\s+(.*))?$", line)
        if not match:
            continue
        mnemonic = match.group(1).lower()
        operands = split_operands(match.group(2) or "")
        instructions.append(Instruction(number, mnemonic, operands, raw.rstrip()))
    return ParsedAssembly(instructions, labels, directives, source_path)


def parse_file(path: str | Path) -> ParsedAssembly:
    file_path = Path(path)
    return parse_text(file_path.read_text(encoding="utf-8"), str(file_path))
