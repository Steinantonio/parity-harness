from __future__ import annotations

from pathlib import Path

from parity_harness.cases import Case
from parity_harness.fingerprint import cases_fingerprint, contract_fingerprint


def test_contract_fingerprint_normalizes_line_endings(tmp_path: Path) -> None:
    lf = tmp_path / "lf.md"
    crlf = tmp_path / "crlf.md"
    lf.write_bytes(b"rule one\nrule two\n")
    crlf.write_bytes(b"rule one\r\nrule two\r\n")

    assert contract_fingerprint(lf) == contract_fingerprint(crlf)


def test_cases_fingerprint_ignores_object_key_order() -> None:
    first = Case(
        id="object",
        op="check",
        input={"a": 1, "b": 2},
        expected={"x": True, "y": False},
        compare="exact",
    )
    second = Case(
        id="object",
        op="check",
        input={"b": 2, "a": 1},
        expected={"y": False, "x": True},
        compare="exact",
    )

    assert cases_fingerprint(1, [first]) == cases_fingerprint(1, [second])


def test_cases_fingerprint_changes_when_expectation_changes() -> None:
    first = Case(
        id="scalar",
        op="check",
        input="x",
        expected=1,
        compare="exact",
    )
    changed = Case(
        id="scalar",
        op="check",
        input="x",
        expected=2,
        compare="exact",
    )

    assert cases_fingerprint(1, [first]) != cases_fingerprint(1, [changed])


def test_cases_fingerprint_changes_when_reason_changes() -> None:
    first = Case(
        id="skip",
        op="check",
        input="x",
        expected=1,
        compare="exact",
        status="skipped",
        reason="flaky upstream",
    )
    changed = Case(
        id="skip",
        op="check",
        input="x",
        expected=1,
        compare="exact",
        status="skipped",
        reason="different reason",
    )

    assert cases_fingerprint(1, [first]) != cases_fingerprint(1, [changed])


def test_cases_hash_ignores_layout_and_line_numbers(tmp_path: Path) -> None:
    import json

    from parity_harness.cases import load_cases

    body = {
        "schemaVersion": 1,
        "contractVersion": 1,
        "cases": [
            {"id": "a", "op": "o", "input": {"id": "a"}, "expected": 1, "compare": "exact"},
            {"id": "b", "op": "o", "input": 2, "expected": 2, "compare": "exact"},
        ],
    }
    compact = tmp_path / "compact.json"
    compact.write_text(json.dumps(body), encoding="utf-8")
    spread = tmp_path / "spread.json"
    spread.write_text("\n\n\n" + json.dumps(body, indent=4), encoding="utf-8")

    first, second = load_cases(compact), load_cases(spread)
    assert [case.line for case in first.cases] != [case.line for case in second.cases]
    assert cases_fingerprint(1, first.cases) == cases_fingerprint(1, second.cases)
