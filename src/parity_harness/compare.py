"""Comparator registry. A case declares its claim; the comparator enforces it."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Any, Iterable

from parity_harness.cases import Case


@dataclass(frozen=True)
class Difference:
    case_id: str
    field: str
    expected: Any
    actual: Any


def _normalize(value: Any) -> Any:
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    if isinstance(value, list):
        return [_normalize(item) for item in value]
    if isinstance(value, dict):
        return {key: _normalize(item) for key, item in value.items()}
    return value


def _without_mask(value: Any, mask: Iterable[str]) -> Any:
    if not isinstance(value, dict):
        return value
    masked = set(mask)
    return {key: item for key, item in value.items() if key not in masked}


def _extract_path(value: Any, path: str | None) -> Any:
    if path is None:
        return value
    current: Any = value
    for segment in path.split("."):
        if segment.endswith("[]"):
            key = segment[:-2]
            if not isinstance(current, dict) or key not in current:
                return None
            items = current[key]
            if not isinstance(items, list):
                return None
            current = items
        elif isinstance(current, list):
            current = [item.get(segment) if isinstance(item, dict) else None for item in current]
        elif isinstance(current, dict):
            current = current.get(segment)
        else:
            return None
    return current


def compare_exact(case: Case, actual: Any) -> Difference | None:
    expected = _normalize(_without_mask(case.expected, case.mask))
    got = _normalize(_without_mask(actual, case.mask))
    if expected == got:
        return None
    return Difference(case.id, "value", expected, got)


def compare_ids(case: Case, actual: Any) -> Difference | None:
    expected = _normalize(case.expected)
    got = _normalize(_extract_path(actual, case.path))
    if expected == got:
        return None
    return Difference(case.id, case.path or "value", expected, got)


def compare_none(case: Case, actual: Any) -> Difference | None:
    """Existence-only comparison: the worker returned something without raising."""
    return None


COMPARATORS = {
    "exact": compare_exact,
    "ids": compare_ids,
    "none": compare_none,
}


def compare(case: Case, actual: Any) -> Difference | None:
    comparator = COMPARATORS.get(case.compare or "")
    if comparator is None:
        raise ValueError(f"comparator not implemented: {case.compare}")
    return comparator(case, actual)
