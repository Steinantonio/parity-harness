from __future__ import annotations

import json
from pathlib import Path

import pytest

from parity_harness.cases import load_cases
from parity_harness.errors import ErrorCode, ParityError

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "tokenizer" / "cases.json"


def test_load_example_cases() -> None:
    case_file = load_cases(EXAMPLE, default_compare="exact")
    assert case_file.contract_version == 1
    assert len(case_file.cases) == 10
    assert case_file.cases[0].id == "tokenize-basic"
    assert case_file.cases[0].source == "hand"


def test_reference_case_requires_review(tmp_path: Path) -> None:
    path = tmp_path / "cases.json"
    path.write_text(
        """
{
  "schemaVersion": 1,
  "contractVersion": 1,
  "cases": [
    {
      "id": "generated",
      "op": "tokenize",
      "input": "x",
      "expected": ["x"],
      "compare": "exact",
      "source": "llm"
    }
  ]
}
""".strip(),
        encoding="utf-8",
    )
    with pytest.raises(ParityError) as exc:
        load_cases(path, default_compare="exact")
    assert "reviewedBy" in str(exc.value)


def test_tolerance_case_requires_tolerance(tmp_path: Path) -> None:
    path = tmp_path / "cases.json"
    path.write_text(
        """
{
  "schemaVersion": 1,
  "contractVersion": 1,
  "cases": [
    {
      "id": "score",
      "op": "score",
      "input": "x",
      "expected": 1.0,
      "compare": "tolerance"
    }
  ]
}
""".strip(),
        encoding="utf-8",
    )
    with pytest.raises(ParityError) as exc:
        load_cases(path)
    assert "tolerance is required" in str(exc.value)


def _load(tmp_path: Path, case: dict | None = None, top: dict | None = None, **case_extra):
    body: dict = {"schemaVersion": 1, "contractVersion": 1}
    if case is None:
        case = {"id": "c", "op": "o", "input": "x", "expected": 1, "compare": "exact"}
    case = {**case, **case_extra}
    body["cases"] = [case]
    body.update(top or {})
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(body), encoding="utf-8")
    return load_cases(path)


def _rejects(tmp_path: Path, needle: str, **kwargs) -> None:
    with pytest.raises(ParityError) as exc:
        _load(tmp_path, **kwargs)
    assert exc.value.code == ErrorCode.CONFIG
    assert needle in str(exc.value)


def test_valid_skipped_case_with_reason_loads(tmp_path: Path) -> None:
    loaded = _load(tmp_path, status="skipped", reason="not ready")
    assert loaded.cases[0].reason == "not ready"


def test_unknown_case_key_rejected(tmp_path: Path) -> None:
    _rejects(tmp_path, "cases[0] has unknown key(s): statuss", statuss="skipped")


def test_unknown_top_level_key_rejected(tmp_path: Path) -> None:
    _rejects(tmp_path, "unknown top-level key", top={"defaultCompare": "exact"})


@pytest.mark.parametrize("status", ["skipped", "known-divergence"])
def test_non_active_requires_reason(tmp_path: Path, status: str) -> None:
    _rejects(tmp_path, "reason must be a non-empty string", status=status)


@pytest.mark.parametrize("reason", ["", "   ", 3])
def test_non_active_rejects_empty_reason(tmp_path: Path, reason: object) -> None:
    _rejects(tmp_path, "reason must be a non-empty string", status="skipped", reason=reason)


def test_reason_on_active_rejected(tmp_path: Path) -> None:
    _rejects(tmp_path, "reason is not allowed on active", reason="why")


@pytest.mark.parametrize(
    ("key", "value"),
    [("path", 1), ("note", 1), ("reviewedBy", 1)],
)
def test_string_fields_must_be_strings(tmp_path: Path, key: str, value: object) -> None:
    extra = {"compare": "ids"} if key == "path" else {}
    _rejects(tmp_path, f"{key} must be a string", **{key: value}, **extra)


@pytest.mark.parametrize("compare", ["exact", "json-subset", "none"])
def test_path_ignored_option_rejected(tmp_path: Path, compare: str) -> None:
    _rejects(tmp_path, "path is ignored", compare=compare, path="$.a")


@pytest.mark.parametrize("compare", ["ids", "none"])
def test_mask_ignored_option_rejected(tmp_path: Path, compare: str) -> None:
    _rejects(tmp_path, "mask is ignored", compare=compare, mask=["a"])


@pytest.mark.parametrize("compare", ["exact", "ids", "json-subset", "none"])
def test_tolerance_ignored_option_rejected(tmp_path: Path, compare: str) -> None:
    _rejects(tmp_path, "tolerance is ignored", compare=compare, tolerance=0.1)


@pytest.mark.parametrize("tolerance", [True, False, -0.1, float("nan"), float("inf"), "0.1"])
def test_bad_tolerance_rejected(tmp_path: Path, tolerance: object) -> None:
    _rejects(tmp_path, "tolerance must be a finite, non-negative", compare="tolerance", tolerance=tolerance)


@pytest.mark.parametrize("key", ["contractVersion", "schemaVersion"])
@pytest.mark.parametrize("value", [True, "1", 1.0])
def test_versions_must_be_int_not_bool(tmp_path: Path, key: str, value: object) -> None:
    with pytest.raises(ParityError) as exc:
        _load(tmp_path, top={key: value})
    assert exc.value.code == ErrorCode.CONFIG
    assert key in str(exc.value)


def _load_one(tmp_path: Path, **overrides: object):
    case = {"id": "c", "op": "tokenize", "input": "x", "expected": ["x"], "compare": "exact"}
    case.update(overrides)
    path = tmp_path / "cases.json"
    path.write_text(
        json.dumps({"schemaVersion": 1, "contractVersion": 1, "cases": [case]}),
        encoding="utf-8",
        newline="\n",
    )
    return load_cases(path)


def test_compare_none_rejects_expected(tmp_path: Path) -> None:
    with pytest.raises(ParityError) as exc:
        _load_one(tmp_path, compare="none")
    assert exc.value.code == ErrorCode.CONFIG
    assert "expected" in str(exc.value)


def test_compare_none_without_expected_is_valid(tmp_path: Path) -> None:
    case = {"id": "c", "op": "tokenize", "input": "x", "compare": "none"}
    path = tmp_path / "cases.json"
    path.write_text(
        json.dumps({"schemaVersion": 1, "contractVersion": 1, "cases": [case]}),
        encoding="utf-8",
        newline="\n",
    )
    assert load_cases(path).cases[0].compare == "none"


@pytest.mark.parametrize(
    "overrides",
    [{"compare": ["exact"]}, {"status": {}}, {"source": []}, {"path": ""}],
)
def test_unhashable_or_empty_values_are_config_errors(
    tmp_path: Path, overrides: dict
) -> None:
    with pytest.raises(ParityError) as exc:
        _load_one(tmp_path, **overrides)
    assert exc.value.code == ErrorCode.CONFIG


def test_unhashable_default_compare_is_a_config_error(tmp_path: Path) -> None:
    case = {"id": "c", "op": "tokenize", "input": "x", "expected": ["x"]}
    path = tmp_path / "cases.json"
    path.write_text(
        json.dumps({"schemaVersion": 1, "contractVersion": 1, "cases": [case]}),
        encoding="utf-8",
        newline="\n",
    )
    with pytest.raises(ParityError) as exc:
        load_cases(path, default_compare=["exact"])  # type: ignore[arg-type]
    assert exc.value.code == ErrorCode.CONFIG
