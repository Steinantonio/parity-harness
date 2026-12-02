"""Comparator registry. A case declares its claim; the comparator enforces it.

Every comparator is deterministic, total and explicit. A comparator never falls
back to "close enough" without a declared tolerance, and never treats an
unknown claim as a pass.
"""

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
    """Remove volatile top-level keys before comparing."""
    if not isinstance(value, dict):
        return value
    masked = set(mask)
    return {key: item for key, item in value.items() if key not in masked}


class _PathNotFound(Exception):
    """Raised when a declared `path` does not exist in the output."""


def _extract_path(value: Any, path: str | None) -> Any:
    if path is None:
        return value
    current: Any = value
    projecting = False
    for segment in path.split("."):
        if segment.endswith("[]"):
            key = segment[:-2]
            if not isinstance(current, dict) or key not in current:
                raise _PathNotFound(path)
            items = current[key]
            if not isinstance(items, list):
                raise _PathNotFound(path)
            current = items
            projecting = True
            continue
        if isinstance(current, list):
            if not projecting:
                raise _PathNotFound(path)
            projecting = False
            projected = []
            for item in current:
                if not isinstance(item, dict) or segment not in item:
                    raise _PathNotFound(path)
                projected.append(item[segment])
            current = projected
        elif isinstance(current, dict):
            if segment not in current:
                raise _PathNotFound(path)
            current = current[segment]
        else:
            raise _PathNotFound(path)
    return current


def _not_found(case: Case, expected: Any) -> Difference:
    return Difference(case.id, f"{case.path} (path not found)", expected, None)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _strict_equal(expected: Any, actual: Any) -> bool:
    """Type-strict equality: bool is never a number, NaN never equals anything."""
    if isinstance(expected, bool) or isinstance(actual, bool):
        return (
            isinstance(expected, bool)
            and isinstance(actual, bool)
            and expected == actual
        )
    if _is_number(expected) or _is_number(actual):
        return _is_number(expected) and _is_number(actual) and expected == actual
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and expected.keys() == actual.keys()
            and all(_strict_equal(expected[key], actual[key]) for key in expected)
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(expected) == len(actual)
            and all(_strict_equal(e, a) for e, a in zip(expected, actual))
        )
    if isinstance(expected, str):
        return isinstance(actual, str) and expected == actual
    return expected is None and actual is None


def _join(prefix: str, key: str) -> str:
    return f"{prefix}.{key}" if prefix else key


def _join_index(prefix: str, index: int) -> str:
    return f"{prefix}[{index}]"


def _subset_difference(
    expected: Any, actual: Any, path: str
) -> tuple[str, Any, Any] | None:
    """Expected is a subset of actual: extra keys in actual are allowed."""
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return (path or "value", expected, actual)
        for key in expected:
            field = _join(path, key)
            if key not in actual:
                return (field, expected[key], None)
            difference = _subset_difference(expected[key], actual[key], field)
            if difference is not None:
                return difference
        return None

    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return (path or "value", expected, actual)
        for index, item in enumerate(expected):
            difference = _subset_difference(
                item, actual[index], _join_index(path, index)
            )
            if difference is not None:
                return difference
        return None

    if not _strict_equal(expected, actual):
        return (path or "value", expected, actual)
    return None


def _tolerance_difference(
    expected: Any, actual: Any, tolerance: float, path: str
) -> tuple[str, Any, Any] | None:
    """Numeric leaves compare within `tolerance`; everything else compares exactly.

    Objects must have the same keys: an unexpected key in the output is a
    divergence, as under `exact` (use `mask` for volatile fields).
    """
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return (path or "value", expected, actual)
        for key in expected:
            field = _join(path, key)
            if key not in actual:
                return (field, expected[key], None)
            difference = _tolerance_difference(
                expected[key], actual[key], tolerance, field
            )
            if difference is not None:
                return difference
        unexpected = sorted(set(actual) - set(expected))
        if unexpected:
            key = unexpected[0]
            return (f"{_join(path, key)} (unexpected key)", None, actual[key])
        return None

    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return (path or "value", expected, actual)
        for index, item in enumerate(expected):
            difference = _tolerance_difference(
                item, actual[index], tolerance, _join_index(path, index)
            )
            if difference is not None:
                return difference
        return None

    if _is_number(expected) and _is_number(actual):
        if abs(expected - actual) <= tolerance:
            return None
        return (path or "value", expected, actual)

    if not _strict_equal(expected, actual):
        return (path or "value", expected, actual)
    return None


def compare_exact(case: Case, actual: Any) -> Difference | None:
    expected = _normalize(_without_mask(case.expected, case.mask))
    got = _normalize(actual)
    if case.path:
        try:
            got = _extract_path(got, case.path)
        except _PathNotFound:
            return _not_found(case, expected)
    got = _without_mask(got, case.mask)
    if _strict_equal(expected, got):
        return None
    return Difference(case.id, case.path or "value", expected, got)


def compare_ids(case: Case, actual: Any) -> Difference | None:
    expected = _normalize(case.expected)
    try:
        got = _normalize(_extract_path(actual, case.path))
    except _PathNotFound:
        return _not_found(case, expected)
    if _strict_equal(expected, got):
        return None
    return Difference(case.id, case.path or "value", expected, got)


def compare_json_subset(case: Case, actual: Any) -> Difference | None:
    expected = _normalize(_without_mask(case.expected, case.mask))
    got = _normalize(_without_mask(actual, case.mask))
    difference = _subset_difference(expected, got, "")
    if difference is None:
        return None
    field, expected_value, actual_value = difference
    return Difference(case.id, field, expected_value, actual_value)


def compare_tolerance(case: Case, actual: Any) -> Difference | None:
    if case.tolerance is None:
        raise ValueError("tolerance comparator requires case.tolerance")
    expected = _normalize(_without_mask(case.expected, case.mask))
    got = _normalize(actual)
    if case.path:
        try:
            got = _extract_path(got, case.path)
        except _PathNotFound:
            return _not_found(case, expected)
    got = _without_mask(got, case.mask)
    difference = _tolerance_difference(expected, got, case.tolerance, "")
    if difference is None:
        return None
    field, expected_value, actual_value = difference
    return Difference(case.id, field, expected_value, actual_value)


def compare_none(case: Case, actual: Any) -> Difference | None:
    """Existence-only comparison: the worker returned something without raising."""
    return None


COMPARATORS = {
    "exact": compare_exact,
    "ids": compare_ids,
    "json-subset": compare_json_subset,
    "tolerance": compare_tolerance,
    "none": compare_none,
}


def compare(case: Case, actual: Any) -> Difference | None:
    comparator = COMPARATORS.get(case.compare or "")
    if comparator is None:
        raise ValueError(f"comparator not implemented: {case.compare}")
    return comparator(case, actual)
