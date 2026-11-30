from __future__ import annotations

from pathlib import Path
from typing import Any

from fakes import FakeWorker

from parity_harness.api import run
from parity_harness.cases import Case, load_cases
from parity_harness.config import load_config
from parity_harness.errors import ErrorCode, ParityError

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "tokenizer" / "parity.yaml"


def load() -> tuple[Any, tuple[Case, ...]]:
    config = load_config(EXAMPLE)
    cases = load_cases(EXAMPLE.parent / "cases.json", "exact").cases
    return config, cases


def test_green_run() -> None:
    config, cases = load()
    report = run(config, cases, [FakeWorker()])
    assert report.ok
    assert report.exit_code == 0
    assert len(report.comparisons) == 10


def test_report_contains_fingerprints_and_worker_contract_versions() -> None:
    config, cases = load()
    report = run(config, cases, [FakeWorker("py")])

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
    report = run(config, cases, [first, second], fail_fast=False)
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
        config, cases, [FakeWorker(outputs={"tokenize-unicode": ["wrong"]})]
    )
    text = report.render_text()
    assert "FAIL tokenize-unicode [fake]" in text
    assert "expected=['ação', 'crédito']" in text
    assert "actual=['wrong']" in text


def test_divergence_is_exit_one() -> None:
    config, cases = load()
    report = run(config, cases, [FakeWorker(outputs={"tokenize-unicode": ["wrong"]})])
    assert not report.ok
    assert report.exit_code == 1
    assert any(comparison.status == "diverged" for comparison in report.comparisons)


def test_version_mismatch_is_exit_three() -> None:
    config, cases = load()
    report = run(config, cases, [FakeWorker(version=2)])
    assert report.exit_code == 3
    assert report.error_code == "E_VERSION"


def test_worker_error_is_exit_two() -> None:
    config, cases = load()
    report = run(
        config,
        cases,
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
        )
    ]
    report = run(config, waived, [FakeWorker()])
    assert report.ok
    assert report.comparisons[0].status == "waived"
