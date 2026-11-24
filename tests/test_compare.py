from __future__ import annotations

from parity_harness.cases import Case
from parity_harness.compare import compare_exact, compare_ids


def make_case(**overrides: object) -> Case:
    defaults: dict[str, object] = {
        "id": "c1",
        "op": "tokenize",
        "input": "x",
        "expected": None,
        "compare": "exact",
    }
    defaults.update(overrides)
    return Case(**defaults)  # type: ignore[arg-type]


def test_exact_match() -> None:
    case = make_case(expected=["a", "b"])
    assert compare_exact(case, ["a", "b"]) is None


def test_exact_divergence() -> None:
    case = make_case(expected=["a", "b"])
    difference = compare_exact(case, ["a", "c"])
    assert difference is not None
    assert difference.field == "value"
    assert difference.expected == ["a", "b"]
    assert difference.actual == ["a", "c"]


def test_exact_normalizes_nfc() -> None:
    case = make_case(expected=["cafe\u0301"])
    assert compare_exact(case, ["café"]) is None


def test_ids_path_matches_in_order() -> None:
    case = make_case(expected=["a", "b"], compare="ids", path="results[].docId")
    actual = {"results": [{"docId": "a"}, {"docId": "b"}]}
    assert compare_ids(case, actual) is None


def test_ids_path_detects_order() -> None:
    case = make_case(expected=["a", "b"], compare="ids", path="results[].docId")
    actual = {"results": [{"docId": "b"}, {"docId": "a"}]}
    difference = compare_ids(case, actual)
    assert difference is not None
    assert difference.field == "results[].docId"
