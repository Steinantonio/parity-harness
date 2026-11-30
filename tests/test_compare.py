from __future__ import annotations

from parity_harness.cases import Case
from parity_harness.compare import (
    compare_exact,
    compare_ids,
    compare_json_subset,
    compare_tolerance,
)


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


def test_mask_ignores_volatile_top_level_field() -> None:
    case = make_case(
        expected={"score": 1, "latency": 5},
        mask=("latency",),
    )
    assert compare_exact(case, {"score": 1, "latency": 9}) is None


def test_mask_ignores_missing_volatile_field() -> None:
    case = make_case(
        expected={"score": 1, "latency": 5},
        mask=("latency",),
    )
    assert compare_exact(case, {"score": 1}) is None


def test_json_subset_allows_extra_fields() -> None:
    case = make_case(
        expected={"grounded": True, "citations": [{"docId": "a"}]},
        compare="json-subset",
    )
    actual = {
        "grounded": True,
        "citations": [{"docId": "a", "title": "unexpected"}],
        "traceId": "ignored",
    }
    assert compare_json_subset(case, actual) is None


def test_json_subset_rejects_missing_field() -> None:
    case = make_case(expected={"grounded": True, "citations": ["a"]}, compare="json-subset")
    difference = compare_json_subset(case, {"grounded": True})
    assert difference is not None
    assert difference.field == "citations"


def test_json_subset_rejects_nested_value() -> None:
    case = make_case(
        expected={"citations": [{"docId": "a"}]},
        compare="json-subset",
    )
    difference = compare_json_subset(case, {"citations": [{"docId": "b"}]})
    assert difference is not None
    assert difference.field == "citations[0].docId"


def test_tolerance_accepts_within() -> None:
    case = make_case(expected=0.8421, compare="tolerance", tolerance=0.0001)
    assert compare_tolerance(case, 0.84215) is None


def test_tolerance_rejects_outside() -> None:
    case = make_case(expected=0.8421, compare="tolerance", tolerance=0.0001)
    difference = compare_tolerance(case, 0.85)
    assert difference is not None
    assert difference.field == "value"


def test_tolerance_recurses_into_structures() -> None:
    case = make_case(
        expected={"score": 1.0, "label": "a", "parts": [0.5, 0.25]},
        compare="tolerance",
        tolerance=0.001,
    )
    actual = {"score": 1.0005, "label": "a", "parts": [0.5004, 0.2502]}
    assert compare_tolerance(case, actual) is None


def test_tolerance_names_the_numeric_field() -> None:
    case = make_case(
        expected={"score": 1.0, "label": "a"},
        compare="tolerance",
        tolerance=0.001,
    )
    difference = compare_tolerance(case, {"score": 1.01, "label": "a"})
    assert difference is not None
    assert difference.field == "score"


def test_tolerance_uses_path() -> None:
    case = make_case(
        expected=0.5,
        compare="tolerance",
        tolerance=0.001,
        path="metrics.score",
    )
    assert compare_tolerance(case, {"metrics": {"score": 0.5005}}) is None


def test_tolerance_requires_tolerance_value() -> None:
    case = make_case(expected=1.0, compare="tolerance", tolerance=None)
    try:
        compare_tolerance(case, 1.0)
    except ValueError as exc:
        assert "tolerance" in str(exc)
    else:  # pragma: no cover - the assertion is the point
        raise AssertionError("expected ValueError")
