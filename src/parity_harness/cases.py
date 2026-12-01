"""Load and validate `cases.json` with strict, fail-closed rules."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from parity_harness.errors import ErrorCode, ParityError

_COMPARATORS = {"ids", "exact", "json-subset", "tolerance", "none"}
_SOURCES = {"hand", "reference", "llm"}
_STATUSES = {"active", "skipped", "known-divergence"}
_TOP_KEYS = {"schemaVersion", "contractVersion", "cases"}
_CASE_KEYS = {
    "id",
    "op",
    "input",
    "expected",
    "compare",
    "path",
    "tolerance",
    "mask",
    "tags",
    "note",
    "source",
    "reviewedBy",
    "status",
    "reason",
}
_PATH_COMPARATORS = {"ids", "exact", "tolerance"}
_ERROR_PATH = "error.code"
_ERROR_PATH_PREFIX = re.compile(r"error(?:[.\[]|$)")
_MASK_COMPARATORS = {"exact", "json-subset", "tolerance"}
_TOLERANCE_COMPARATORS = {"tolerance"}


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _optional_str(item: dict[str, Any], key: str, where: str) -> str | None:
    value = item.get(key)
    if value is not None and not isinstance(value, str):
        _fail(f"{where}.{key} must be a string")
    return value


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
    reason: str | None = None
    line: int | None = None

    @property
    def expects_error(self) -> bool:
        """True for a typed-error case: `compare: exact` on `path: error.code`."""
        return self.compare == "exact" and self.path == _ERROR_PATH


@dataclass(frozen=True)
class CaseFile:
    schema_version: int
    contract_version: int
    cases: tuple[Case, ...]


def _reject_constant(name: str) -> Any:
    _fail(f"cases file contains non-standard JSON constant {name}", "use strict JSON")


def reject_non_finite_float(text: str) -> float:
    """`parse_float` hook: `1e400` parses to inf without going through `parse_constant`."""
    value = float(text)
    if not math.isfinite(value):
        raise ValueError(f"non-finite number {text} is not valid JSON")
    return value


def has_unencodable_text(value: Any) -> bool:
    """True if any string or object key (at any depth) cannot be encoded as UTF-8."""
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            try:
                item.encode("utf-8")
            except UnicodeEncodeError:
                return True
        elif isinstance(item, dict):
            stack.extend(item.keys())
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
    return False


_JSON_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|[{}\[\]]')
_ID_VALUE = re.compile(r'\s*:\s*"')


def _case_id_lines(text: str) -> list[int]:
    """1-based line of each case object's own `"id"` key, in file order.

    Only keys directly inside an element of the top-level `cases` array count, so a
    nested `"id"` in an `input` or `expected` value is never taken for a case id.
    """
    lines: list[int] = []
    depth = 0
    for match in _JSON_TOKEN.finditer(text):
        token = match.group()
        if token in "{[":
            depth += 1
        elif token in "}]":
            depth -= 1
        elif depth == 3 and token == '"id"' and _ID_VALUE.match(text, match.end()):
            lines.append(text.count("\n", 0, match.start()) + 1)
    return lines


def load_cases(path: str | Path, default_compare: str | None = None) -> CaseFile:
    case_path = Path(path)
    if not case_path.is_file():
        _fail(f"cases file not found: {case_path}")

    try:
        text = case_path.read_text(encoding="utf-8")
        raw = json.loads(
            text,
            parse_constant=_reject_constant,
            parse_float=reject_non_finite_float,
        )
    except json.JSONDecodeError as exc:
        _fail(f"invalid JSON in {case_path}: {exc}")
    except UnicodeDecodeError as exc:
        _fail(f"cases file is not valid UTF-8: {case_path}: {exc}")
    except OSError as exc:
        _fail(f"cannot read cases file {case_path}: {exc}")
    except RecursionError:
        _fail(f"cases file is nested too deeply: {case_path}")
    except ValueError as exc:
        _fail(f"invalid JSON in {case_path}: {exc}")
    if has_unencodable_text(raw):
        _fail(f"cases file contains a string that is not valid Unicode (lone surrogate): {case_path}")

    if not isinstance(raw, dict):
        _fail("cases file must be a JSON object")

    unknown_top = sorted(set(raw) - _TOP_KEYS)
    if unknown_top:
        _fail(
            f"unknown top-level key(s) in cases: {', '.join(unknown_top)}",
            f"allowed keys: {sorted(_TOP_KEYS)}",
        )

    schema_version = raw.get("schemaVersion")
    if not _is_int(schema_version) or schema_version != 1:
        _fail("unsupported schemaVersion in cases", f"expected 1, got {schema_version!r}")

    contract_version = raw.get("contractVersion")
    if not _is_int(contract_version):
        _fail("cases.contractVersion must be an integer")

    cases_raw = raw.get("cases")
    if not isinstance(cases_raw, list) or not cases_raw:
        _fail("cases must be a non-empty list")

    cases: list[Case] = []
    id_lines = _case_id_lines(text)
    lines_known = len(id_lines) == len(cases_raw)
    seen: set[str] = set()
    for index, item in enumerate(cases_raw):
        where = f"cases[{index}]"
        if not isinstance(item, dict):
            _fail(f"{where} must be an object")

        unknown = sorted(set(item) - _CASE_KEYS)
        if unknown:
            _fail(
                f"{where} has unknown key(s): {', '.join(unknown)}",
                f"allowed keys: {sorted(_CASE_KEYS)}",
            )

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
        if not isinstance(compare, str) or compare not in _COMPARATORS:
            _fail(f"{where}.compare is unknown", f"expected one of {sorted(_COMPARATORS)}")
        if "expected" not in item and compare != "none":
            _fail(f"{where}.expected is required unless compare is none")

        source = item.get("source", "hand")
        if not isinstance(source, str) or source not in _SOURCES:
            _fail(f"{where}.source is unknown", f"expected one of {sorted(_SOURCES)}")
        reviewed_by = _optional_str(item, "reviewedBy", where)
        if source in {"reference", "llm"} and not reviewed_by:
            _fail(f"{where}.reviewedBy is required for source={source}")

        status = item.get("status", "active")
        if not isinstance(status, str) or status not in _STATUSES:
            _fail(f"{where}.status is unknown", f"expected one of {sorted(_STATUSES)}")

        reason = item.get("reason")
        if status == "active":
            if "reason" in item:
                _fail(
                    f"{where}.reason is not allowed on active cases",
                    "reason applies only to status skipped or known-divergence",
                )
        elif not isinstance(reason, str) or not reason.strip():
            _fail(
                f"{where}.reason must be a non-empty string when status is {status}",
                "explain why the case is not enforced",
            )

        path_value = _optional_str(item, "path", where)
        if path_value == "":
            _fail(f"{where}.path must be a non-empty string")
        note = _optional_str(item, "note", where)
        if path_value is not None and _ERROR_PATH_PREFIX.match(path_value):
            expected_code = item.get("expected")
            if (
                path_value != _ERROR_PATH
                or compare != "exact"
                or not isinstance(expected_code, str)
                or not expected_code
                or "mask" in item
            ):
                _fail(
                    f"{where} declares an error case (path {path_value!r}) incorrectly",
                    'an error case is exactly {"compare": "exact", "path": "error.code", '
                    '"expected": "<non-empty code>"} with no mask; error.message is never compared',
                )
        if path_value is not None and compare not in _PATH_COMPARATORS:
            _fail(
                f"{where}.path is ignored by compare={compare}",
                f"path is accepted only by: {sorted(_PATH_COMPARATORS)}",
            )
        if "mask" in item and compare not in _MASK_COMPARATORS:
            _fail(
                f"{where}.mask is ignored by compare={compare}",
                f"mask is accepted only by: {sorted(_MASK_COMPARATORS)}",
            )
        if "tolerance" in item and compare not in _TOLERANCE_COMPARATORS:
            _fail(
                f"{where}.tolerance is ignored by compare={compare}",
                f"tolerance is accepted only by: {sorted(_TOLERANCE_COMPARATORS)}",
            )

        if "expected" in item and compare == "none":
            _fail(
                f"{where}.expected is ignored by compare=none",
                "none checks only that the worker answered without error",
            )

        mask = item.get("mask", [])
        if not isinstance(mask, list) or not all(isinstance(field, str) for field in mask):
            _fail(f"{where}.mask must be a list of strings")

        tags = item.get("tags", [])
        if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
            _fail(f"{where}.tags must be a list of strings")

        tolerance = item.get("tolerance")
        if tolerance is not None and (
            isinstance(tolerance, bool)
            or not isinstance(tolerance, (int, float))
            or not math.isfinite(tolerance)
            or tolerance < 0
        ):
            _fail(f"{where}.tolerance must be a finite, non-negative number")
        if compare == "tolerance" and tolerance is None:
            _fail(f"{where}.tolerance is required when compare is tolerance")

        line = id_lines[index] if lines_known else None
        cases.append(
            Case(
                id=case_id,
                op=op,
                input=item["input"],
                expected=item.get("expected"),
                compare=compare,
                path=path_value,
                tolerance=float(tolerance) if tolerance is not None else None,
                mask=tuple(mask),
                tags=tuple(tags),
                note=note,
                source=source,
                reviewed_by=reviewed_by,
                status=status,
                reason=reason,
                line=line,
            )
        )

    return CaseFile(schema_version=1, contract_version=contract_version, cases=tuple(cases))
