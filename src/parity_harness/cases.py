"""Load and validate `cases.json` with strict, fail-closed rules."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from parity_harness.errors import ErrorCode, ParityError

_COMPARATORS = {"ids", "exact", "json-subset", "tolerance", "none"}
_SOURCES = {"hand", "reference", "llm"}
_STATUSES = {"active", "skipped", "known-divergence"}


def _fail(message: str, hint: str | None = None) -> None:
    raise ParityError(ErrorCode.CONFIG, message, hint=hint)


@dataclass(frozen=True)
class Case:
    id: str
    op: str
    input: Any
    expected: Any
    compare: str | None = None
    path: str | None = None
    tolerance: float | None = None
    mask: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    note: str | None = None
    source: str = "hand"
    reviewed_by: str | None = None
    status: str = "active"


@dataclass(frozen=True)
class CaseFile:
    schema_version: int
    contract_version: int
    cases: tuple[Case, ...]


def load_cases(path: str | Path, default_compare: str | None = None) -> CaseFile:
    case_path = Path(path)
    if not case_path.is_file():
        _fail(f"cases file not found: {case_path}")

    try:
        raw = json.loads(case_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        _fail(f"invalid JSON in {case_path}: {exc}")

    if not isinstance(raw, dict):
        _fail("cases file must be a JSON object")

    schema_version = raw.get("schemaVersion")
    if schema_version != 1:
        _fail("unsupported schemaVersion in cases", f"expected 1, got {schema_version!r}")

    contract_version = raw.get("contractVersion")
    if not isinstance(contract_version, int):
        _fail("cases.contractVersion must be an integer")

    cases_raw = raw.get("cases")
    if not isinstance(cases_raw, list) or not cases_raw:
        _fail("cases must be a non-empty list")

    cases: list[Case] = []
    seen: set[str] = set()
    for index, item in enumerate(cases_raw):
        where = f"cases[{index}]"
        if not isinstance(item, dict):
            _fail(f"{where} must be an object")

        case_id = item.get("id")
        if not isinstance(case_id, str) or not case_id:
            _fail(f"{where}.id must be a non-empty string")
        if case_id in seen:
            _fail(f"duplicate case id: {case_id}")
        seen.add(case_id)

        op = item.get("op")
        if not isinstance(op, str) or not op:
            _fail(f"{where}.op must be a non-empty string")
        if "input" not in item:
            _fail(f"{where}.input is required")

        compare = item.get("compare", default_compare)
        if compare is None:
            _fail(f"{where}.compare is required when cases.defaultCompare is absent")
        if compare not in _COMPARATORS:
            _fail(f"{where}.compare is unknown", f"expected one of {sorted(_COMPARATORS)}")
        if "expected" not in item and compare != "none":
            _fail(f"{where}.expected is required unless compare is none")

        source = item.get("source", "hand")
        if source not in _SOURCES:
            _fail(f"{where}.source is unknown", f"expected one of {sorted(_SOURCES)}")
        reviewed_by = item.get("reviewedBy")
        if source in {"reference", "llm"} and not reviewed_by:
            _fail(f"{where}.reviewedBy is required for source={source}")

        status = item.get("status", "active")
        if status not in _STATUSES:
            _fail(f"{where}.status is unknown", f"expected one of {sorted(_STATUSES)}")

        mask = item.get("mask", [])
        if not isinstance(mask, list) or not all(isinstance(field, str) for field in mask):
            _fail(f"{where}.mask must be a list of strings")

        tags = item.get("tags", [])
        if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
            _fail(f"{where}.tags must be a list of strings")

        tolerance = item.get("tolerance")
        if tolerance is not None and not isinstance(tolerance, (int, float)):
            _fail(f"{where}.tolerance must be a number")
        if compare == "tolerance" and tolerance is None:
            _fail(f"{where}.tolerance is required when compare is tolerance")

        cases.append(
            Case(
                id=case_id,
                op=op,
                input=item["input"],
                expected=item.get("expected"),
                compare=compare,
                path=item.get("path"),
                tolerance=float(tolerance) if tolerance is not None else None,
                mask=tuple(mask),
                tags=tuple(tags),
                note=item.get("note"),
                source=source,
                reviewed_by=reviewed_by,
                status=status,
            )
        )

    return CaseFile(schema_version=1, contract_version=contract_version, cases=tuple(cases))
