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


def test_exact_rejects_bool_vs_number() -> None:
    assert compare_exact(make_case(expected=True), 1) is not None
    assert compare_exact(make_case(expected=0), False) is not None
    assert compare_exact(make_case(expected={"ok": False}), {"ok": 0}) is not None
    assert compare_exact(make_case(expected=[1]), [True]) is not None


def test_exact_number_compares_by_value() -> None:
    assert compare_exact(make_case(expected=1), 1.0) is None
    assert compare_exact(make_case(expected={"n": 2.0}), {"n": 2}) is None


def test_exact_nan_diverges() -> None:
    nan = float("nan")
    assert compare_exact(make_case(expected=nan), nan) is not None
    assert compare_exact(make_case(expected=[nan]), [nan]) is not None


def test_ids_rejects_bool_vs_number() -> None:
    case = make_case(expected=[True], compare="ids", path="results[].flag")
    assert compare_ids(case, {"results": [{"flag": 1}]}) is not None


def test_json_subset_rejects_bool_vs_number() -> None:
    case = make_case(expected={"ok": True}, compare="json-subset")
    assert compare_json_subset(case, {"ok": 1, "extra": 1}) is not None
    case = make_case(expected={"n": [1]}, compare="json-subset")
    assert compare_json_subset(case, {"n": [True]}) is not None


def test_tolerance_rejects_bool_vs_number() -> None:
    case = make_case(expected={"ok": True}, compare="tolerance", tolerance=0.5)
    assert compare_tolerance(case, {"ok": 1}) is not None
    case = make_case(expected=1, compare="tolerance", tolerance=0.5)
    assert compare_tolerance(case, True) is not None


def test_tolerance_nan_diverges() -> None:
    case = make_case(expected=1.0, compare="tolerance", tolerance=0.5)
    assert compare_tolerance(case, float("nan")) is not None


def test_ids_missing_path_diverges_even_with_null_expectations() -> None:
    case = make_case(expected=[None, None], compare="ids", path="results[].docld")
    difference = compare_ids(case, {"results": [{"docId": 1}, {"docId": 2}]})
    assert difference is not None
    assert "results[].docld" in difference.field
    assert "not found" in difference.field
    assert difference.actual is None


def test_ids_missing_key_inside_projection_diverges() -> None:
    case = make_case(expected=["a", None], compare="ids", path="results[].docId")
    difference = compare_ids(case, {"results": [{"docId": "a"}, {"other": 1}]})
    assert difference is not None
    assert "not found" in difference.field


def test_ids_present_null_value_still_matches() -> None:
    case = make_case(expected=[None], compare="ids", path="results[].docId")
    assert compare_ids(case, {"results": [{"docId": None}]}) is None


def test_tolerance_missing_path_diverges() -> None:
    case = make_case(
        expected=None, compare="tolerance", tolerance=0.1, path="metrics.score"
    )
    difference = compare_tolerance(case, {"metrics": {"scor": 0.5}})
    assert difference is not None
    assert "metrics.score" in difference.field
    assert "not found" in difference.field
    assert difference.actual is None


def test_exact_honours_path() -> None:
    case = make_case(path="a.b", expected=1)
    assert compare_exact(case, {"a": {"b": 1}, "noise": 9}) is None
    difference = compare_exact(case, {"a": {"b": 2}})
    assert difference is not None
    assert difference.field == "a.b"
    assert difference.actual == 2


def test_exact_path_not_found_is_a_divergence() -> None:
    difference = compare_exact(make_case(path="a.b", expected=1), {"a": {}})
    assert difference is not None
    assert "path not found" in difference.field


def test_exact_masks_the_value_at_path() -> None:
    case = make_case(path="a", expected={"x": 1}, mask=("ts",))
    assert compare_exact(case, {"a": {"x": 1, "ts": 99}, "ts": 5}) is None
    difference = compare_exact(case, {"a": {"x": 2, "ts": 99}})
    assert difference is not None
    assert difference.actual == {"x": 2}


def test_exact_path_to_a_masked_top_level_key_is_still_found() -> None:
    case = make_case(path="a", expected=1, mask=("a",))
    assert compare_exact(case, {"a": 1}) is None


def test_tolerance_masks_the_value_at_path() -> None:
    case = make_case(
        compare="tolerance", tolerance=0.5, path="a", expected={"x": 1.0}, mask=("ts",)
    )
    assert compare_tolerance(case, {"a": {"x": 1.2, "ts": 99}}) is None
    assert compare_tolerance(case, {"a": {"x": 2.0, "ts": 99}}) is not None


def test_tolerance_rejects_an_unexpected_key() -> None:
    case = Case(
        id="t",
        op="o",
        input=None,
        expected={"score": 1.0},
        compare="tolerance",
        tolerance=0.1,
    )
    difference = compare_tolerance(case, {"score": 1.05, "extra": "x"})
    assert difference is not None
    assert difference.field == "extra (unexpected key)"
    assert difference.actual == "x"


def test_tolerance_mask_allows_a_volatile_key() -> None:
    case = Case(
        id="t",
        op="o",
        input=None,
        expected={"score": 1.0},
        compare="tolerance",
        tolerance=0.1,
        mask=("latencyMs",),
    )
    assert compare_tolerance(case, {"score": 1.05, "latencyMs": 12}) is None
