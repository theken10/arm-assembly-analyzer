"""Source-order register dependency and intraprocedural control-flow analysis.

These reports are static estimates. They do not model condition-code dependencies,
interprocedural call effects, speculative execution, or path-sensitive register state.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .parser import ParsedAssembly


CONDITIONAL_BRANCHESES = {"cbz", "cbnz", "tbz", "tbnz"}


def analyze_register_dependencies(parsed: ParsedAssembly, max_edges: int = 500) -> dict[str, Any]:
    """Collect source-order RAW, WAR and WAW register dependencies."""
    from .analysis import _register_roles

    last_writer: dict[str, int] = {}
    readers_since_write: dict[str, list[int]] = defaultdict(list)
    counts = {"RAW": 0, "WAR": 0, "WAW": 0}
    edges: list[dict[str, Any]] = []

    def add(kind: str, register: str, source: int, target: int) -> None:
        counts[kind] += 1
        if len(edges) < max_edges:
            edges.append({
                "type": kind,
                "register": register,
                "from_instruction": source,
                "to_instruction": target,
                "from_line": parsed.instructions[source].line_number,
                "to_line": parsed.instructions[target].line_number,
            })

    for index, instruction in enumerate(parsed.instructions):
        reads, writes = _register_roles(instruction)
        for register in dict.fromkeys(reads):
            writer = last_writer.get(register)
            if writer is not None:
                add("RAW", register, writer, index)
            readers_since_write[register].append(index)

        for register in dict.fromkeys(writes):
            writer = last_writer.get(register)
            if writer is not None:
                add("WAW", register, writer, index)
            for reader in dict.fromkeys(readers_since_write[register]):
                if reader != index:
                    add("WAR", register, reader, index)
            readers_since_write[register].clear()
            last_writer[register] = index

    return {
        "method": "source-order register read/write approximation",
        "counts": counts,
        "total_dependencies": sum(counts.values()),
        "edges_returned": len(edges),
        "edges_truncated": sum(counts.values()) > len(edges),
        "edges": edges,
        "limitations": [
            "Register roles are inferred heuristically from common AArch64 operand forms.",
            "Dependencies are reported in source order and are not path-sensitive across branches.",
            "Condition flags and implicit architectural side effects are not fully modelled.",
        ],
    }


def build_control_flow(parsed: ParsedAssembly) -> dict[str, Any]:
    """Build a basic-block view with direct local branch edges where resolvable."""
    from .analysis import _direct_branch_symbol, category

    instructions = parsed.instructions
    if not instructions:
        return {"block_count": 0, "blocks": [], "edges": [], "unresolved_targets": []}

    line_to_index = {ins.line_number: i for i, ins in enumerate(instructions)}
    label_to_index: dict[str, int] = {}
    for line, name in parsed.labels:
        later = [idx for source_line, idx in line_to_index.items() if source_line >= line]
        if later:
            label_to_index[name] = min(later)

    leaders = {0}
    for line, _ in parsed.labels:
        next_indexes = [idx for source_line, idx in line_to_index.items() if source_line >= line]
        if next_indexes:
            leaders.add(min(next_indexes))

    branch_indexes: set[int] = set()
    for index, ins in enumerate(instructions):
        kind = category(ins.mnemonic)
        is_control_transfer = kind == "branch"
        if is_control_transfer:
            branch_indexes.add(index)
            symbol = _direct_branch_symbol(ins)
            if symbol in label_to_index:
                leaders.add(label_to_index[symbol])
            if index + 1 < len(instructions):
                leaders.add(index + 1)
        elif kind == "call" and index + 1 < len(instructions):
            leaders.add(index + 1)

    starts = sorted(leaders)
    blocks: list[dict[str, Any]] = []
    index_to_block: dict[int, int] = {}
    for block_id, start in enumerate(starts):
        end = (starts[block_id + 1] - 1) if block_id + 1 < len(starts) else len(instructions) - 1
        for instruction_index in range(start, end + 1):
            index_to_block[instruction_index] = block_id
        blocks.append({
            "id": block_id,
            "start_line": instructions[start].line_number,
            "end_line": instructions[end].line_number,
            "instruction_count": end - start + 1,
            "first_mnemonic": instructions[start].mnemonic,
            "last_mnemonic": instructions[end].mnemonic,
            "successors": [],
        })

    edge_set: set[tuple[int, int, str]] = set()
    unresolved: list[dict[str, Any]] = []

    def add_edge(source_block: int, target_index: int | None, kind: str) -> None:
        if target_index is None or target_index not in index_to_block:
            return
        target_block = index_to_block[target_index]
        if source_block != target_block:
            edge_set.add((source_block, target_block, kind))

    for block_id, block in enumerate(blocks):
        end_index = starts[block_id + 1] - 1 if block_id + 1 < len(starts) else len(instructions) - 1
        last = instructions[end_index]
        mnemonic = last.mnemonic
        target_symbol = _direct_branch_symbol(last) if category(mnemonic) == "branch" else None
        target_index = label_to_index.get(target_symbol) if target_symbol else None

        if mnemonic == "b" or mnemonic in {"br", "ret"}:
            if mnemonic == "b":
                add_edge(block_id, target_index, "branch")
                if target_symbol and target_index is None:
                    unresolved.append({"line": last.line_number, "target": target_symbol})
        elif mnemonic in CONDITIONAL_BRANCHES or mnemonic.startswith("b."):
            add_edge(block_id, target_index, "taken")
            if target_symbol and target_index is None:
                unresolved.append({"line": last.line_number, "target": target_symbol})
            add_edge(block_id, end_index + 1 if end_index + 1 < len(instructions) else None, "fallthrough")
        elif mnemonic == "br":
            pass
        else:
            add_edge(block_id, end_index + 1 if end_index + 1 < len(instructions) else None, "fallthrough")

    for source, target, kind in sorted(edge_set):
        blocks[source]["successors"].append({"block": target, "kind": kind})

    return {
        "block_count": len(blocks),
        "edge_count": len(edge_set),
        "blocks": blocks,
        "edges": [{"from": source, "to": target, "kind": kind} for source, target, kind in sorted(edge_set)],
        "unresolved_targets": unresolved,
        "limitations": [
            "Only direct local branch labels are resolved; indirect and external targets remain unresolved.",
            "Calls are treated as returning to the following block.",
            "The graph is a source-level structural approximation, not a verified execution CFG.",
        ],
    }
