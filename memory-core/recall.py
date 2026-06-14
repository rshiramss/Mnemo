"""Format hybrid_recall rows into the injected memory block.

The proxy prepends this block to the outbound request. Lessons baked in:
  - Don't starve the block: cntxt proved 78->2,058 tokens moved accuracy 20%->52%.
    So we include the full top-K (~8) rather than over-trimming.
  - Retrieve broadly (no chunk_type auto-filter) — that filter regressed cntxt 66%->56%.
  - Group by type for legibility; tag tried_and_failed clearly so the model avoids dead-ends.
"""
from __future__ import annotations

from typing import List

_TYPE_LABEL = {
    "tried_and_failed": "⚠ Tried and failed",
    "decision": "Decision",
    "finding": "Finding",
    "convention": "Convention",
    "state": "Current state",
    "question": "Open question",
    "reference": "Reference",
    "context": "Context",
}

# tried_and_failed and decision lead — they're what keep the model from repeating mistakes.
_ORDER = ["tried_and_failed", "decision", "convention", "state", "finding",
          "question", "reference", "context"]


def format_recall_block(rows: List[dict]) -> str:
    if not rows:
        return ""

    by_type: dict[str, list[str]] = {}
    for r in rows:
        by_type.setdefault(r["chunk_type"], []).append(r["content"].strip())

    lines = ["## Mnemo — relevant memory from past sessions"]
    for ctype in _ORDER:
        items = by_type.get(ctype)
        if not items:
            continue
        lines.append(f"\n### {_TYPE_LABEL.get(ctype, ctype)}")
        for item in items:
            lines.append(f"- {item}")
    # any unknown types not in _ORDER
    for ctype, items in by_type.items():
        if ctype in _ORDER:
            continue
        lines.append(f"\n### {_TYPE_LABEL.get(ctype, ctype)}")
        for item in items:
            lines.append(f"- {item}")

    return "\n".join(lines).strip()
