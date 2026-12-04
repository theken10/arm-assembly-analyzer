"""Instruction classification and heuristic metric extraction."""

from __future__ import annotations
from collections import Counter
from dataclasses import asdict
import re
from typing import Any
from .parser import ParsedAssembly, Instruction

LOADS = {"ldr", "ldrb", "ldrh", "ldrsw", "ldp", "ldur", "ldurb", "ldurh", "ldxr", "ldaxr"}
STORES = {"str", "strb", "strh", "stp", "stur", "sturb", "sturh", "stxr", "stlxr"}
COMPARE = {"cmp", "cmn", "tst", "teq"}
CALLS = {"bl", "blr"}
UNCOND_BRANCH = {"b", "br", "ret"}
CONDITIONAL_BRANCH = {"cbz", "cbnz", "tbz", "tbnz"}
DATA_OPS = {
    "add", "adds", "sub", "subs", "mul", "madd", "msub", "smull", "umull",
    "and", "ands", "orr", "eor", "bic", "lsl", "lsr", "asr", "ror",
    "mov", "movz", "movk", "movn", "neg", "mvn", "adr", "adrp",
    "sxtw", "uxtw", "sxtb", "sxth", "csel", "csinc", "cset"
}
REGISTER_RE = re.compile(r"(?<![\w])(?:[xw](?:[0-9]|[12][0-9]|30)|[vqdshb](?:[0-9]|[12][0-9]|3[01])|sp|wsp|xzr|wzr|fp|lr)(?![\w])", re.I)


def category(mnemonic: str) -> str:
    m = mnemonic.lower()
    if m in LOADS or m in STORES or m.startswith(("ld", "st")):
        return "memory"
    if m in CALLS:
        return "call"
    if m in UNCOND_BRANCH or m in CONDITIONAL_BRANCH or m.startswith("b."):
        return "branch"
    if m in COMPARE:
        return "compare"
    if m in DATA_OPS or m.startswith(("fadd", "fsub", "fmul", "fdiv", "fcmp", "scvtf", "ucvtf")):
        return "data_processing"
    if m in {"svc", "hvc", "smc", "brk", "nop", "wfi", "isb", "dsb", "dmb"}:
        return "system"
    return "other"


def registers_in(text: str) -> list[str]:
    return [match.group(0).lower() for match in REGISTER_RE.finditer(text)]


def _register_roles(ins: Instruction) -> tuple[list[str], list[str]]:
    """Approximate register reads/writes using common AArch64 operand conventions."""
    regs_by_operand = [registers_in(op) for op in ins.operands]
    all_regs = [r for group in regs_by_operand for r in group]
    m = ins.mnemonic
    if not all_regs:
        return [], []
    if m in LOADS:
        return all_regs[1:], regs_by_operand[0]
    if m in STORES:
        return all_regs, []
    if m in CALLS:
        return all_regs, []
    if m in UNCOND_BRANCH or m in CONDITIONAL_BRANCH or m.startswith("b."):
        return all_regs, []
    if m in COMPARE or m.startswith(("cmp", "tst", "fcmp")):
        return all_regs, []
    if m.startswith(("str", "stp", "stur", "stx")):
        return all_regs, []
    if m in {"mov", "movz", "movn", "adr", "adrp", "cset"}:
        return all_regs[1:], all_regs[:1]
    return all_regs[1:], all_regs[:1]


def analyze(parsed: ParsedAssembly) -> dict[str, Any]:
    mnemonics = Counter(ins.mnemonic for ins in parsed.instructions)
    categories = Counter(category(ins.mnemonic) for ins in parsed.instructions)
    register_reads, register_writes = Counter(), Counter()
    load_count = store_count = branch_count = call_count = 0
    memory_operands = []
    branch_targets = []
    for ins in parsed.instructions:
        reads, writes = _register_roles(ins)
        register_reads.update(reads)
        register_writes.update(writes)
        if category(ins.mnemonic) == "memory":
            if ins.mnemonic in LOADS or ins.mnemonic.startswith("ld"):
                load_count += 1
            else:
                store_count += 1
            memory_operands.extend(op for op in ins.operands if "[" in op)
        if category(ins.mnemonic) == "branch":
            branch_count += 1
            if ins.operands:
                branch_targets.append({"line": ins.line_number, "mnemonic": ins.mnemonic,
                                       "target": ins.operands[-1]})
        if category(ins.mnemonic) == "call":
            call_count += 1

    total = len(parsed.instructions)
    return {
        "source_path": parsed.source_path,
        "architecture_profile": "aarch64",
        "summary": {
            "instruction_count": total,
            "label_count": len(parsed.labels),
            "directive_count": len(parsed.directives),
            "unique_mnemonics": len(mnemonics),
            "branch_count": branch_count,
            "call_count": call_count,
            "load_count": load_count,
            "store_count": store_count,
        },
        "instruction_frequency": dict(mnemonics.most_common()),
        "category_frequency": dict(categories.most_common()),
        "register_usage": {
            "reads": dict(register_reads.most_common()),
            "writes": dict(register_writes.most_common()),
        },
        "memory_operands": memory_operands,
        "branch_targets": branch_targets,
        "labels": [{"line": line, "name": name} for line, name in parsed.labels],
        "instructions": [asdict(ins) for ins in parsed.instructions],
    }
