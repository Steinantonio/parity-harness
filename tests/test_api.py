from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fakes import FakeWorker, case_file

from parity_harness.api import run
from parity_harness.cases import Case, CaseFile, load_cases
from parity_harness.config import load_config
from parity_harness.errors import ErrorCode, ParityError, WorkerErrorReply
from parity_harness.fingerprint import cases_fingerprint

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "tokenizer" / "parity.yaml"


def load() -> tuple[Any, tuple[Case, ...]]:
    config = load_config(EXAMPLE)
    cases = load_cases(EXAMPLE.parent / "cases.json", "exact").cases
    return config, cases


def test_green_run() -> None:
    config, cases = load()
    report = run(config, case_file(cases), [FakeWorker()])
    assert report.ok
    assert report.exit_code == 0
    assert len(report.comparisons) == 10


def test_report_contains_fingerprints_and_worker_contract_versions() -> None:
    config, cases = load()
    report = run(config, case_file(cases), [FakeWorker("py")])

    assert report.contract_hash == config.contract_hash
    assert report.cases_hash is not None
    assert report.cases_hash.startswith("sha256:")
    assert report.worker_contract_versions == {"py": 1}

    payload = report.to_dict()
    assert payload["contractHash"] == config.contract_hash
    assert payload["casesHash"] == report.cases_hash
    assert payload["workerContractVersions"] == {"py": 1}


def test_every_worker_runs_every_case_in_order() -> None:
    config, cases = load()
    first, second = FakeWorker("a"), FakeWorker("b")
    report = run(config, case_file(cases), [first, second], fail_fast=False)
    expected_order = [case.id for case in cases]
    assert first.calls == expected_order
    assert second.calls == expected_order
    assert [comparison.worker_id for comparison in report.comparisons] == [
        "a",
        "b",
    ] * len(cases)


def test_text_report_names_case_field_and_values() -> None:
    config, cases = load()
    report = run(
        config, case_file(cases), [FakeWorker(outputs={"tokenize-unicode": ["wrong"]})]
    )
    text = report.render_text()
    assert "FAIL tokenize-unicode [fake]" in text
    assert "expected=['ação', 'crédito']" in text
    assert "actual=['wrong']" in text


def test_divergence_is_exit_one() -> None:
    config, cases = load()
    report = run(config, case_file(cases), [FakeWorker(outputs={"tokenize-unicode": ["wrong"]})])
    assert not report.ok
    assert report.exit_code == 1
    assert any(comparison.status == "diverged" for comparison in report.comparisons)


def test_version_mismatch_is_exit_three() -> None:
    config, cases = load()
    report = run(config, case_file(cases), [FakeWorker(version=2)])
    assert report.exit_code == 3
    assert report.error_code == "E_VERSION"


def test_worker_error_is_exit_two() -> None:
    config, cases = load()
    report = run(
        config,
        case_file(cases),
        [FakeWorker(error=ParityError(ErrorCode.WORKER, "boom"))],
    )
    assert report.exit_code == 2
    assert any(comparison.status == "error" for comparison in report.comparisons)


def test_known_divergence_is_waived() -> None:
    config, _ = load()
    waived = [
        Case(
            id="waived",
            op="tokenize",
            input="x",
            expected=["x"],
            compare="exact",
            status="known-divergence",
            reason="tracked upstream",
        ),
        Case(id="active", op="tokenize", input="y", expected=["y"], compare="exact"),
    ]
    report = run(config, case_file(waived), [FakeWorker()])
    assert report.ok
    assert report.comparisons[0].status == "waived"
    assert report.comparisons[0].reason == "tracked upstream"


def _skipped(case_id: str = "skipped") -> Case:
    return Case(
        id=case_id,
        op="tokenize",
        input="x",
        expected=["x"],
        compare="exact",
        status="skipped",
        reason="not ready",
    )


def test_cases_version_mismatch_is_gated_before_any_case_runs() -> None:
    config, cases = load()
    worker = FakeWorker()
    versioned = CaseFile(schema_version=1, contract_version=2, cases=cases)
    report = run(config, versioned, [worker])
    assert report.error_code == ErrorCode.VERSION.value
    assert report.exit_code == 3
    assert report.cases_contract_version == 2
    assert "cases=2" in report.errors[0]
    assert worker.calls == []
    assert report.to_dict()["casesContractVersion"] == 2


def test_matching_cases_version_is_reported() -> None:
    config, cases = load()
    versioned = CaseFile(schema_version=1, contract_version=1, cases=cases)
    report = run(config, versioned, [FakeWorker()])
    assert report.ok
    assert "casesContractVersion: v1" in report.render_text()


def test_all_skipped_run_is_a_config_error() -> None:
    config, _ = load()
    report = run(config, case_file([_skipped()]), [FakeWorker()])
    assert not report.ok
    assert report.error_code == ErrorCode.CONFIG.value
    assert report.exit_code == 2
    assert "no case was executed" in report.errors[0]


def test_skip_reason_is_reported_next_to_an_active_match() -> None:
    config, _ = load()
    active = Case(id="active", op="tokenize", input="y", expected=["y"], compare="exact")
    report = run(config, case_file([_skipped(), active]), [FakeWorker()])
    assert report.exit_code == 0
    assert report.to_dict()["comparisons"][0]["reason"] == "not ready"
    assert "SKIPPED skipped [*] not ready" in report.render_text()


def test_run_rejects_a_bare_sequence_of_cases() -> None:
    config, cases = load()
    with pytest.raises(TypeError):
        run(config, cases, [FakeWorker()])  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        run(config, list(cases), [FakeWorker()])  # type: ignore[arg-type]


def test_cases_hash_uses_the_case_file_contract_version() -> None:
    config, cases = load()
    report = run(config, case_file(cases, contract_version=2), [FakeWorker()])
    assert report.error_code == ErrorCode.VERSION.value
    assert report.cases_hash == cases_fingerprint(2, cases)


def _error_case(case_id: str = "err", code: str = "INVALID_ARGUMENT") -> Case:
    return Case(
        id=case_id,
        op="tokenize",
        input=None,
        expected=code,
        compare="exact",
        path="error.code",
    )


def _reply(code: str, message: str = "m") -> WorkerErrorReply:
    return WorkerErrorReply(
        ErrorCode.WORKER, f"failed: {code}: {message}", reply_code=code, reply_message=message
    )


def test_error_case_matches_when_code_equals_and_message_differs() -> None:
    config, _ = load()
    worker = FakeWorker(outputs={"err": _reply("INVALID_ARGUMENT", "another wording")})
    report = run(config, case_file([_error_case()]), [worker])
    assert report.ok
    assert report.comparisons[0].status == "matched"


def test_error_case_diverges_on_a_different_code() -> None:
    config, _ = load()
    worker = FakeWorker(outputs={"err": _reply("OTHER")})
    report = run(config, case_file([_error_case()]), [worker])
    assert report.exit_code == 1
    difference = report.comparisons[0].difference
    assert difference is not None
    assert (difference.field, difference.expected, difference.actual) == (
        "error.code",
        "INVALID_ARGUMENT",
        "OTHER",
    )


def test_error_case_diverges_when_the_worker_returns_a_result() -> None:
    config, _ = load()
    report = run(config, case_file([_error_case()]), [FakeWorker(outputs={"err": "fine"})])
    assert report.exit_code == 1
    difference = report.comparisons[0].difference
    assert difference is not None
    assert difference.field.startswith("error.code")
    assert "result instead of an error" in difference.field
    assert difference.expected == "INVALID_ARGUMENT"
    assert difference.actual == "fine"
    report.to_json()


def test_non_error_case_with_ok_false_is_worker_error_naming_the_code() -> None:
    config, _ = load()
    case = Case(id="plain", op="tokenize", input="x", expected=["x"], compare="exact")
    report = run(config, case_file([case]), [FakeWorker(outputs={"plain": _reply("E_BOOM")})])
    assert report.exit_code == 2
    assert report.comparisons[0].status == "error"
    assert "E_BOOM" in (report.comparisons[0].error or "")


def test_fail_fast_finishes_the_case_on_every_worker() -> None:
    config, _ = load()
    cases = [
        Case(id="one", op="t", input="x", expected=["x"], compare="exact"),
        Case(id="two", op="t", input="y", expected=["y"], compare="exact"),
    ]
    first = FakeWorker("a", outputs={"one": ["bad"]})
    second = FakeWorker("b", outputs={"one": ["worse"]})
    report = run(config, case_file(cases), [first, second], fail_fast=True)
    assert [(c.case_id, c.worker_id, c.status) for c in report.comparisons] == [
        ("one", "a", "diverged"),
        ("one", "b", "diverged"),
    ]
    assert first.calls == ["one"]
    assert second.calls == ["one"]


def test_fail_fast_stops_before_the_next_case_after_an_error() -> None:
    config, _ = load()
    cases = [
        Case(id="one", op="t", input="x", expected=["x"], compare="exact"),
        Case(id="two", op="t", input="y", expected=["y"], compare="exact"),
    ]
    bad = FakeWorker("a", outputs={"one": ParityError(ErrorCode.WORKER, "boom")})
    good = FakeWorker("b")
    report = run(config, case_file(cases), [bad, good], fail_fast=True)
    assert [(c.worker_id, c.status) for c in report.comparisons] == [("a", "error"), ("b", "matched")]
    assert good.calls == ["one"]
