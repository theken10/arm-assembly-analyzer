"""Rule-based review hints; these are heuristics, not compiler diagnostics."""

from typing import Any


def generate_hints(report: dict[str, Any]) -> list[dict[str, str]]:
    hints = []
    summary = report["summary"]
    freq = report["instruction_frequency"]
    if summary["instruction_count"] == 0:
        hints.append({"severity": "info", "code": "NO_INSTRUCTIONS",
                      "message": "No instructions were recognized. Check the input syntax and file format."})
        return hints
    if summary["load_count"] + summary["store_count"] > summary["instruction_count"] * 0.5:
        hints.append({"severity": "info", "code": "MEMORY_HEAVY",
                      "message": "Memory instructions form a large share of this file; inspect access patterns and data locality."})
    if summary["branch_count"] > summary["instruction_count"] * 0.25:
        hints.append({"severity": "info", "code": "BRANCH_DENSE",
                      "message": "Branch instructions are frequent; review control-flow structure and branch conditions."})
    if freq.get("nop", 0):
        hints.append({"severity": "info", "code": "NOP_PRESENT",
                      "message": f"Found {freq['nop']} NOP instruction(s); verify that each is intentional."})
    if summary["call_count"]:
        hints.append({"severity": "info", "code": "CALLS_PRESENT",
                      "message": "Function calls are present; verify calling-convention and register-preservation requirements."})
    if not hints:
        hints.append({"severity": "info", "code": "NO_RULE_TRIGGERED",
                      "message": "No heuristic review rules were triggered. This does not prove the assembly is optimal or correct."})
    return hints
