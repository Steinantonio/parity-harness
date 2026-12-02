"""Tests that kill specific mutants of the comparator core (see scripts/mutation.py).

Each test names the behaviour a mutation would change. All are deterministic and in-process.
"""

from __future__ import annotations

import dataclasses

import pytest
from test_compare import make_case

from parity_harness.compare import (
    Difference,
    _strict_equal,
    compare_exact,
    compare_json_subset,
    compare_tolerance,
)

LONG = list(range(300))  # longer than CPython's small-int cache, so `is` != `==` on lengths


def test_difference_is_immutable() -> None:
    difference = Difference("c1", "value", 1, 2)
    with pytest.raises(dataclasses.FrozenInstanceError):
        difference.field = "other"  # type: ignore[misc]


def test_path_through_a_string_that_contains_the_key_is_not_found() -> None:
    case = make_case(expected=[1], path="a.k[]")
    difference = compare_exact(case, {"a": "k"})
    assert difference is not None
    assert difference.field == "a.k[] (path not found)"


def test_false_does_not_equal_true() -> None:
    assert not _strict_equal(False, True)
    assert compare_exact(make_case(expected=False), True) is not None


def test_long_equal_lists_are_strictly_equal() -> None:
    assert _strict_equal(LONG, list(LONG))


def test_json_subset_top_level_type_mismatch_is_named_value() -> None:
    difference = compare_json_subset(make_case(expected={"a": 1}, compare="json-subset"), [1])
    assert difference is not None
    assert difference.field == "value"
    difference = compare_json_subset(make_case(expected=[1], compare="json-subset"), {"a": 1})
    assert difference is not None
    assert difference.field == "value"


def test_json_subset_nested_mismatch_keeps_its_path() -> None:
    case = make_case(expected={"a": [1, 2]}, compare="json-subset")
    difference = compare_json_subset(case, {"a": [1]})
    assert difference is not None
    assert difference.field == "a"
    difference = compare_json_subset(make_case(expected={"a": {"b": 1}}, compare="json-subset"), {"a": 5})
    assert difference is not None
    assert difference.field == "a"


def test_json_subset_shorter_list_is_a_divergence_not_an_error() -> None:
    case = make_case(expected=[1, 2, 3], compare="json-subset")
    assert compare_json_subset(case, [1, 2]) is not None


def test_json_subset_long_equal_lists_match() -> None:
    case = make_case(expected=LONG, compare="json-subset")
    assert compare_json_subset(case, list(LONG)) is None


def test_tolerance_top_level_type_mismatch_is_named_value() -> None:
    base = {"compare": "tolerance", "tolerance": 0.1}
    difference = compare_tolerance(make_case(expected={"a": 1}, **base), [1])
    assert difference is not None
    assert difference.field == "value"
    difference = compare_tolerance(make_case(expected=[1], **base), {"a": 1})
    assert difference is not None
    assert difference.field == "value"


def test_tolerance_nested_mismatch_keeps_its_path() -> None:
    base = {"compare": "tolerance", "tolerance": 0.1}
    difference = compare_tolerance(make_case(expected={"a": [1, 2]}, **base), {"a": [1]})
    assert difference is not None
    assert difference.field == "a"
    difference = compare_tolerance(make_case(expected={"a": {"b": 1}}, **base), {"a": 5})
    assert difference is not None
    assert difference.field == "a"


def test_tolerance_shorter_list_is_a_divergence_not_an_error() -> None:
    case = make_case(expected=[1.0, 2.0, 3.0], compare="tolerance", tolerance=0.1)
    assert compare_tolerance(case, [1.0, 2.0]) is not None


def test_tolerance_long_equal_lists_match() -> None:
    case = make_case(expected=LONG, compare="tolerance", tolerance=0.1)
    assert compare_tolerance(case, list(LONG)) is None


def test_tolerance_reports_the_first_unexpected_key_in_sorted_order() -> None:
    case = make_case(expected={"k": 1}, compare="tolerance", tolerance=0.1)
    difference = compare_tolerance(case, {"k": 1, "z": 3, "b": 2})
    assert difference is not None
    assert difference.field == "b (unexpected key)"
    assert difference.actual == 2
    nested = make_case(expected={"o": {"k": 1}}, compare="tolerance", tolerance=0.1)
    difference = compare_tolerance(nested, {"o": {"k": 1, "z": 3, "b": 2}})
    assert difference is not None
    assert difference.field == "o.b (unexpected key)"


def test_tolerance_non_numeric_leaf_mismatch_is_named_value() -> None:
    case = make_case(expected="a", compare="tolerance", tolerance=0.1)
    difference = compare_tolerance(case, "b")
    assert difference is not None
    assert difference.field == "value"
    nested = make_case(expected={"k": "a"}, compare="tolerance", tolerance=0.1)
    difference = compare_tolerance(nested, {"k": "b"})
    assert difference is not None
    assert difference.field == "k"
