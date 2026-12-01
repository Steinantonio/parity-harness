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


@pytest.mark.parametrize("compare", ["json-subset", "none"])
def test_path_ignored_option_rejected(tmp_path: Path, compare: str) -> None:
    _rejects(tmp_path, "path is ignored", compare=compare, path="$.a")


@pytest.mark.parametrize("compare", ["ids", "none"])
def test_mask_ignored_option_rejected(tmp_path: Path, compare: str) -> None:
    _rejects(tmp_path, "mask is ignored", compare=compare, mask=["a"])


@pytest.mark.parametrize("compare", ["exact", "ids", "json-subset", "none"])
def test_tolerance_ignored_option_rejected(tmp_path: Path, compare: str) -> None:
    _rejects(tmp_path, "tolerance is ignored", compare=compare, tolerance=0.1)


@pytest.mark.parametrize("tolerance", [True, False, -0.1, "0.1"])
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


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_non_standard_json_constants_are_config_errors(
    tmp_path: Path, constant: str
) -> None:
    path = tmp_path / "cases.json"
    path.write_text(
        '{"schemaVersion": 1, "contractVersion": 1, "cases": [{"id": "c", "op": "o", '
        f'"input": {constant}, "expected": 1, "compare": "exact"}}]}}',
        encoding="utf-8",
        newline="\n",
    )
    with pytest.raises(ParityError) as exc:
        load_cases(path)
    assert exc.value.code == ErrorCode.CONFIG
    assert constant in str(exc.value)


# -- Phase 2 review fixes -------------------------------------------------------


def _write_raw(tmp_path: Path, data: bytes | str):
    path = tmp_path / "cases.json"
    if isinstance(data, str):
        data = data.encode("utf-8")
    path.write_bytes(data)
    return path


_CASE_TEMPLATE = (
    '{"schemaVersion": 1, "contractVersion": 1, "cases": '
    '[{"id": "c", "op": "o", "input": %s, "expected": 1, "compare": "exact"}]}'
)


@pytest.mark.parametrize(
    "literal", ["1e400", "-1e400", r'"\ud800"', r'{"\udfff": 1}', r'["ok", "\ud800"]']
)
def test_non_finite_and_lone_surrogate_in_cases_are_config_errors(tmp_path: Path, literal: str) -> None:
    with pytest.raises(ParityError) as exc:
        load_cases(_write_raw(tmp_path, _CASE_TEMPLATE % literal))
    assert exc.value.code == ErrorCode.CONFIG


def test_non_utf8_cases_file_is_config_error(tmp_path: Path) -> None:
    with pytest.raises(ParityError) as exc:
        load_cases(_write_raw(tmp_path, b'{"schemaVersion": "\xff"}'))
    assert exc.value.code == ErrorCode.CONFIG
    assert "cases.json" in str(exc.value)


def test_deeply_nested_cases_file_is_config_error(tmp_path: Path) -> None:
    with pytest.raises(ParityError) as exc:
        load_cases(_write_raw(tmp_path, "[" * 100000 + "]" * 100000))
    assert exc.value.code == ErrorCode.CONFIG
    assert "cases.json" in str(exc.value)


def test_unreadable_cases_file_is_config_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _write_raw(tmp_path, "{}")

    def deny(self: Path, *args: object, **kwargs: object) -> str:
        raise PermissionError("denied")

    monkeypatch.setattr(Path, "read_text", deny)
    with pytest.raises(ParityError) as exc:
        load_cases(path)
    assert exc.value.code == ErrorCode.CONFIG
    assert "cases.json" in str(exc.value)


def test_case_lines_for_the_example() -> None:
    case_file = load_cases(EXAMPLE, default_compare="exact")
    text = EXAMPLE.read_text(encoding="utf-8").splitlines()
    assert case_file.cases[0].line == 6
    for case in case_file.cases:
        assert case.line is not None
        assert f'"id": "{case.id}"' in text[case.line - 1]


def test_case_line_skips_nested_id_keys_in_earlier_inputs(tmp_path: Path) -> None:
    path = tmp_path / "cases.json"
    path.write_text(
        "{\n"
        '  "schemaVersion": 1,\n'
        '  "contractVersion": 1,\n'
        '  "cases": [\n'
        '    {"id": "first", "op": "o", "compare": "exact", "expected": 1,\n'
        '     "input": {"id": "second"}},\n'
        '    {"id": "second", "op": "o", "compare": "exact", "expected": 1,\n'
        '     "input": 1}\n'
        "  ]\n"
        "}\n",
        encoding="utf-8",
    )
    loaded = load_cases(path)
    assert [case.line for case in loaded.cases] == [5, 7]


def test_exact_accepts_a_normal_path(tmp_path: Path) -> None:
    loaded = _load(tmp_path, compare="exact", path="a.b")
    assert loaded.cases[0].path == "a.b"
    assert not loaded.cases[0].expects_error


def test_error_case_loads(tmp_path: Path) -> None:
    loaded = _load(tmp_path, compare="exact", path="error.code", expected="INVALID_ARGUMENT")
    assert loaded.cases[0].expects_error


@pytest.mark.parametrize("compare", ["json-subset", "none"])
def test_path_still_rejected_on_json_subset_and_none(tmp_path: Path, compare: str) -> None:
    _rejects(tmp_path, "path is ignored", compare=compare, path="a")


@pytest.mark.parametrize(
    "extra",
    [
        {"path": "error", "expected": "X"},
        {"path": "error.message", "expected": "X"},
        {"path": "error.code", "expected": "X", "compare": "json-subset"},
        {"path": "error.code", "expected": "X", "compare": "ids"},
        {"path": "error.code", "expected": ""},
        {"path": "error.code", "expected": 3},
        {"path": "error.code", "expected": "X", "mask": ["a"]},
    ],
)
def test_invalid_error_case_declarations_are_config_errors(tmp_path: Path, extra: dict) -> None:
    _rejects(tmp_path, "error case", **extra)


def test_error_case_requires_expected(tmp_path: Path) -> None:
    case = {"id": "c", "op": "o", "input": "x", "compare": "exact", "path": "error.code"}
    with pytest.raises(ParityError) as exc:
        _load(tmp_path, case=case)
    assert exc.value.code == ErrorCode.CONFIG
