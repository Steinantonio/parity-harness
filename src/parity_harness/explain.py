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


_BLIND_SPOTS = {
    "ids": "everything not at `path` is ignored",
    "exact": (
        "extra fields break it; numbers compare by value (1 == 1.0); "
        "booleans never equal numbers; use json-subset when extra fields are legitimate"
    ),
    "json-subset": "extra data in the output is invisible",
    "tolerance": "a change smaller than the tolerance slips through",
    "none": "only checks that the worker answered without error",
}
_ERROR_BLIND_SPOT = (
    "only error.code is compared; the message never is; "
    "mutations do not apply to error replies"
)


def blind_spot(case: Case) -> str | None:
    if case.expects_error:
        return _ERROR_BLIND_SPOT
    parts = []
    base = _BLIND_SPOTS.get(case.compare)
    if base:
        parts.append(base)
    if case.path and case.compare != "ids":
        parts.append(f"only the value at `{case.path}` is compared")
    if case.mask:
        parts.append(f"masked keys {', '.join(case.mask)} are not compared")
    return "; ".join(parts) if parts else None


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
    spot = blind_spot(case)
    if spot:
        lines.append(f"blind spot: {spot}")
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
