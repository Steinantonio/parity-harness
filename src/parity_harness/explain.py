"""Render one case and its comparator for `parity explain`."""

from __future__ import annotations

import json
from collections.abc import Sequence

from parity_harness.cases import Case
from parity_harness.errors import ErrorCode, ParityError


def find_case(cases: Sequence[Case], case_id: str) -> Case:
    for case in cases:
        if case.id == case_id:
            return case
    raise ParityError(
        ErrorCode.CONFIG,
        f"unknown case: {case_id}",
        hint="check the ids in the cases file",
    )


def render_case(case: Case) -> str:
    lines = [
        f"case: {case.id}",
        f"op: {case.op}",
        f"status: {case.status}",
        f"compare: {case.compare}",
    ]
    if case.path:
        lines.append(f"path: {case.path}")
    if case.tolerance is not None:
        lines.append(f"tolerance: {case.tolerance}")
    if case.mask:
        lines.append(f"mask: {', '.join(case.mask)}")
    lines.append(f"source: {case.source}")
    if case.reviewed_by:
        lines.append(f"reviewedBy: {case.reviewed_by}")
    lines.append("input: " + json.dumps(case.input, ensure_ascii=False, sort_keys=True))
    lines.append(
        "expected: " + json.dumps(case.expected, ensure_ascii=False, sort_keys=True)
    )
    if case.note:
        lines.append(f"note: {case.note}")
    return "\n".join(lines)
