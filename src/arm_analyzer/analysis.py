"""Instruction classification and heuristic metric extraction.

Register roles are inferred from common AArch64 operand conventions. They are
useful for code exploration, not a formal instruction-semantics engine.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict
import re
from typing import Any

from .parser import ParsedAssembly, Instruction
from .dataflow import analyze_register_dependencies, build_control_flow

LOADS = {
    "ldr", "ldrb", "ldrh", "ldrsw", "ldp", "ldnp", "ldpsw", "ldur",
    "ldurb", "ldurh", "ldxr", "ldaxr", "ldar", "ldarb", "ldarh",
}
PAIR_LOADS = {"ldp", "ldnp", "ldpsw"}
STORES = {
    "str", "strb", "strh", "stp", "stnp", "stur", "sturb", "sturh",
    "stxr", "stlxr", "stlr", "stlrb", "stlrh",
}
EXCLUSIVE_STORES = {"stxr", "stlxr"}
COMPARE = {"cmp", "cmn", "tst", "teq"}
CALLS = {"bl", "blr"}
UNCOND_BRANCH = {"b", "br", "ret"}
CONDITIONAL_BRANCH = {"cbz", "cbnz", "tbz", "tbnz"}
DATA_OPS = {
    "add", "adds", "sub", "subs", "adc", "adcs", "sbc", "sbcs",
    "mul", "madd", "msub", "smull", "umull", "smulh", "umulh",
    "sdiv", "udiv", "and", "ands", "orr", "orn", "eor", "eon",
    "bic", "bics", "lsl", "lsr", "asr", "ror", "mov", "movz",
    "movk", "movn", "neg", "negs", "mvn", "adr", "adrp",
    "sxtb", "sxth", "sxtw", "uxtb", "uxth", "uxtw", "csel",
    "csinc", "csinv", "csneg", "cset", "csetm", "cinc", "cinv",
    "cneg", "bfi", "bfxil", "ubfiz", "ubfx", "sbfx", "sbfiz",
    "extr", "rbit", "rev", "clz", "cls",
}
READ_MODIFY_WRITE = {"movk", "adc", "adcs", "sbc", "sbcs", "cinc", "cinv", "cneg"}
REGISTER_RE = re.compile(
    r"(?<![\w])(?:[xw](?:[0-9]|[12][0-9]|3[01])|[vqdshbz](?:[0-9]|[12][0-9]|3[01])|"
    r"p(?:[0-9]|1[0-5])|sp|wsp|xzr|wzr|fp|lr)(?![\w])",
    re.I,
)


def category(mnemonic: str) -> str:
    m = mnemonic.lower()
    if m in CALLS:
        return "call"
    if m in LOADS or m in STORES or m.startswith(("ld", "st")):
        return "memory"
    if m in COMPARE or m.startswith(("cmp", "cmn", "tst", "teq", "fcmp", "ccmp", "ccmn")):
        return "compare"
    if m in UNCOND_BRANCH or m in CONDITIONAL_BRANCH or m.startswith("b."):
        return "branch"
    if m in DATA_OPS or m.startswith((
        "fadd", "fsub", "fmul", "fdiv", "fmla", "fmls",
        "scvtf", "ucvtf", "fcvt", "sxt", "uxt",
    )):
        return "data_processing"
    if m in {"svc", "hvc", "smc", "brk", "nop", "wfi", "isb", "dsb", "dmb"}:
        return "system"
    return "other"


def registers_in(text: str) -> list[str]:
    return [match.group(0).lower() for match in REGISTER_RE.finditer(text)]


def _flatten(groups: list[list[str]]) -> list[str]:
    return [register for group in groups for register in group]


def _memory_base_register(ins: Instruction) -> str | None:
    for operand in ins.operands:
        if "[" in operand and "]" in operand:
            address = operand.split("[", 1)[1].split("]", 1)[0]
            regs = registers_in(address)
            return regs[0] if regs else None
    return None


def _has_writeback(ins: Instruction) -> bool:
    for index, operand in enumerate(ins.operands):
        if "[" in operand and "]" in operand:
            # Pre-index: [xN, #offset]! ; post-index: [xN], #offset
            return operand.rstrip().endswith("!") or index < len(ins.operands) - 1
    return False


def _register_roles(ins: Instruction) -> tuple[list[str], list[str]]:
    """Return approximate (reads, writes) for common AArch64 instruction forms."""
    groups = [registers_in(operand) for operand in ins.operands]
    all_regs = _flatten(groups)
    m = ins.mnemonic

    if m == "ret" and not all_regs:
        return ["x30"], []
    if not all_regs:
        return [], []

    if m.startswith("ld"):
        # Pair loads write both destination operands; remaining operands are addressing reads.
        if m in {"ldp", "ldnp", "ldpsw"}:
            reads = _flatten(groups[2:])
            writes = _flatten(groups[:2])
        else:
            reads = _flatten(groups[1:])
            writes = groups[0][:]
        if _has_writeback(ins):
            base = _memory_base_register(ins)
            if base:
                writes.append(base)
        return reads, writes

    if m.startswith("st"):
        if m in EXCLUSIVE_STORES:
            # STXR/STLXR write the status register in operand 0 and read the value/address.
            reads = _flatten(groups[1:])
            writes = groups[0][:]
        else:
            reads = all_regs[:]
            writes = []
        if _has_writeback(ins):
            base = _memory_base_register(ins)
            if base:
                writes.append(base)
        return reads, writes

    if m in CALLS or m in UNCOND_BRANCH or m in CONDITIONAL_BRANCH or m.startswith("b."):
        return all_regs, []

    if m in COMPARE or m.startswith(("cmp", "cmn", "tst", "teq", "fcmp", "ccmp", "ccmn")):
        return all_regs, []

    if m in {"mov", "movz", "movn", "adr", "adrp", "cset", "csetm"}:
        return _flatten(groups[1:]), groups[0][:]

    if m in READ_MODIFY_WRITE:
        return groups[0][:] + _flatten(groups[1:]), groups[0][:]

    # Most three-operand arithmetic and logical instructions write operand 0
    # and read the remaining operands. This remains a heuristic for ISA aliases.
    return _flatten(groups[1:]), groups[0][:]


def _direct_branch_symbol(ins: Instruction) -> str | None:
    if not ins.operands or ins.mnemonic == "br":
        return None
    target = ins.operands[-1].strip()
    if not target or target.startswith("#") or target in {".", "pc"}:
        return None
    if registers_in(target):
        return None
    if re.fullmatch(r"[-+]?(?:0x[0-9a-f]+|\d+)", target, re.I):
        return None
    return re.split(r"[+-]", target, maxsplit=1)[0].strip() or None


def analyze(parsed: ParsedAssembly) -> dict[str, Any]:
    mnemonics = Counter(ins.mnemonic for ins in parsed.instructions)
    categories = Counter(category(ins.mnemonic) for ins in parsed.instructions)
    register_reads: Counter[str] = Counter()
    register_writes: Counter[str] = Counter()
    load_count = store_count = branch_count = call_count = 0
    memory_operands: list[str] = []
    branch_targets: list[dict[str, Any]] = []
    unresolved_branch_targets: list[dict[str, Any]] = []
    label_names = {name for _, name in parsed.labels}
    label_lines: dict[str, list[int]] = {}
    for line, name in parsed.labels:
        label_lines.setdefault(name, []).append(line)
    duplicate_labels = [
        {"name": name, "lines": lines}
        for name, lines in label_lines.items()
        if len(lines) > 1
    ]

    for ins in parsed.instructions:
        reads, writes = _register_roles(ins)
        register_reads.update(reads)
        register_writes.update(writes)
        kind = category(ins.mnemonic)

        if kind == "memory":
            if ins.mnemonic.startswith("ld"):
                load_count += 1
            else:
                store_count += 1
            memory_operands.extend(op for op in ins.operands if "[" in op)

        if kind == "branch":
            branch_count += 1
            if ins.operands:
                target = ins.operands[-1]
                branch_targets.append({
                    "line": ins.line_number,
                    "mnemonic": ins.mnemonic,
                    "target": target,
                })
            symbol = _direct_branch_symbol(ins)
            if symbol and symbol not in label_names:
                unresolved_branch_targets.append({
                    "line": ins.line_number,
                    "mnemonic": ins.mnemonic,
                    "target": symbol,
                })

        if kind == "call":
            call_count += 1

    total = len(parsed.instructions)
    return {
        "source_path": parsed.source_path,
        "architecture_profile": "aarch64",
        "summary": {
            "instruction_count": total,
            "label_count": len(parsed.labels),
            "duplicate_label_count": len(duplicate_labels),
            "directive_count": len(parsed.directives),
            "unique_mnemonics": len(mnemonics),
            "branch_count": branch_count,
            "call_count": call_count,
            "load_count": load_count,
            "store_count": store_count,
            "unique_registers_read": len(register_reads),
            "unique_registers_written": len(register_writes),
        },
        "instruction_frequency": dict(mnemonics.most_common()),
        "category_frequency": dict(categories.most_common()),
        "register_usage": {
            "reads": dict(register_reads.most_common()),
            "writes": dict(register_writes.most_common()),
        },
        "memory_operands": memory_operands,
        "branch_targets": branch_targets,
        "unresolved_branch_targets": unresolved_branch_targets,
        "duplicate_labels": duplicate_labels,
        "register_dependencies": analyze_register_dependencies(parsed),
        "control_flow": build_control_flow(parsed),
        "labels": [{"line": line, "name": name} for line, name in parsed.labels],
        "instructions": [asdict(ins) for ins in parsed.instructions],
    }
