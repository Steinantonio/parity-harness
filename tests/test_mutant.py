from __future__ import annotations

from pathlib import Path

import pytest
from fakes import FakeWorker, case_file

from parity_harness.cases import Case, CaseFile, load_cases
from parity_harness.config import load_config
from parity_harness.errors import ErrorCode, ParityError, WorkerErrorReply
from parity_harness.mutant import MUTATIONS, MutantResult, check_mutant

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "tokenizer" / "parity.yaml"


def load() -> tuple[object, tuple[Case, ...]]:
    config = load_config(EXAMPLE)
    cases = load_cases(EXAMPLE.parent / "cases.json", "exact").cases
    return config, cases


def test_accent_folding_is_detected() -> None:
    config, cases = load()
    results = check_mutant(config, case_file(cases), [FakeWorker()], mutation="lower-vs-invariant")
    assert len(results) == 1
    assert results[0].changed
    assert results[0].detected
    assert results[0].divergences >= 1
    assert results[0].exit_code == 0


def test_blind_comparator_is_exit_one() -> None:
    config, _ = load()
    case = Case(id="blind", op="tokenize", input="x", expected=None, compare="none")
    worker = FakeWorker(outputs={"blind": ["a", "b"]})
    results = check_mutant(config, case_file([case]), [worker], mutation="drop-last")
    assert results[0].changed
    assert not results[0].detected
    assert results[0].exit_code == 1


def test_no_op_mutation_is_exit_two() -> None:
    config, _ = load()
    case = Case(id="empty", op="tokenize", input="", expected=[], compare="exact")
    results = check_mutant(config, case_file([case]), [FakeWorker()], mutation="drop-last")
    assert not results[0].changed
    assert results[0].exit_code == 2


def test_red_baseline_blocks_the_mutant_run() -> None:
    config, cases = load()
    worker = FakeWorker(outputs={"tokenize-unicode": ["wrong"]})
    results = check_mutant(config, case_file(cases), [worker], mutation="duplicate-last")
    assert results[0].exit_code == 2
    assert results[0].error is not None
    assert "baseline" in results[0].error
    assert "tokenize-unicode" in results[0].error


def test_case_filter_keeps_the_cases_file_version() -> None:
    config, cases = load()
    versioned = CaseFile(schema_version=1, contract_version=2, cases=cases)
    results = check_mutant(config, versioned, [FakeWorker()], case_id="tokenize-basic")
    assert results[0].error is not None
    assert "contractVersion mismatch" in results[0].error


def test_unknown_mutation_is_config_error() -> None:
    config, cases = load()
    with pytest.raises(ParityError) as exc:
        check_mutant(config, case_file(cases), [FakeWorker()], mutation="nope")
    assert exc.value.code == ErrorCode.CONFIG


def test_unknown_worker_is_config_error() -> None:
    config, cases = load()
    with pytest.raises(ParityError) as exc:
        check_mutant(config, case_file(cases), [FakeWorker("a")], worker_id="b")
    assert exc.value.code == ErrorCode.CONFIG


def test_unknown_case_is_config_error() -> None:
    config, cases = load()
    with pytest.raises(ParityError) as exc:
        check_mutant(config, case_file(cases), [FakeWorker()], case_id="nope")
    assert exc.value.code == ErrorCode.CONFIG


def test_worker_filter_mutates_only_the_selected_worker() -> None:
    config, cases = load()
    results = check_mutant(
        config, case_file(cases), [FakeWorker("a"), FakeWorker("b")], worker_id="b"
    )
    assert [result.worker_id for result in results] == ["b"]


def test_case_filter_limits_the_mutation_scope() -> None:
    config, cases = load()
    results = check_mutant(
        config, case_file(cases), [FakeWorker()], case_id="tokenize-unicode"
    )
    assert results[0].divergences == 1


@pytest.mark.parametrize("name", sorted(MUTATIONS))
def test_every_mutation_is_total(name: str) -> None:
    mutation = MUTATIONS[name]
    for value in (None, 1, "x", [], [1, 2, 3], {"a": "ção"}):
        mutation(value)


def test_exact_mutation_is_detected() -> None:
    config, _ = load()
    case = Case(
        id="exact",
        op="tokenize",
        input="x",
        expected=["ação"],
        compare="exact",
    )
    worker = FakeWorker(outputs={"exact": ["ação"]})
    results = check_mutant(
        config, case_file([case]), [worker], mutation="lower-vs-invariant"
    )
    assert results[0].detected


def test_ids_mutation_is_detected() -> None:
    config, _ = load()
    case = Case(
        id="ids",
        op="search",
        input="x",
        expected=["a", "b"],
        compare="ids",
    )
    worker = FakeWorker(outputs={"ids": ["a", "b"]})
    results = check_mutant(config, case_file([case]), [worker], mutation="drop-last")
    assert results[0].detected


def test_json_subset_mutation_is_detected() -> None:
    config, _ = load()
    case = Case(
        id="subset",
        op="answer",
        input="x",
        expected={"label": "ação", "grounded": True},
        compare="json-subset",
    )
    worker = FakeWorker(
        outputs={"subset": {"label": "ação", "grounded": True}}
    )
    results = check_mutant(
        config, case_file([case]), [worker], mutation="lower-vs-invariant"
    )
    assert results[0].detected


def test_tolerance_mutation_is_detected() -> None:
    config, _ = load()
    case = Case(
        id="score",
        op="score",
        input="x",
        expected={"score": 1.0},
        compare="tolerance",
        tolerance=0.001,
    )
    worker = FakeWorker(outputs={"score": {"score": 1.0}})
    results = check_mutant(config, case_file([case]), [worker], mutation="bump-number")
    assert results[0].detected


def test_check_mutant_rejects_a_bare_sequence_of_cases() -> None:
    config, cases = load()
    with pytest.raises(TypeError):
        check_mutant(config, list(cases), [FakeWorker()])  # type: ignore[arg-type]


def test_cases_version_mismatch_is_exit_three() -> None:
    config, cases = load()
    results = check_mutant(config, case_file(cases, contract_version=2), [FakeWorker()])
    assert results[0].error is not None
    assert results[0].error_code is ErrorCode.VERSION
    assert results[0].exit_code == 3


def test_other_errors_stay_exit_two() -> None:
    result = MutantResult("w", changed=False, detected=False, divergences=0, error="x")
    assert result.exit_code == 2


def test_error_case_in_the_suite_does_not_break_the_mutant_check() -> None:
    config, cases = load()
    error_case = Case(
        id="err", op="tokenize", input=None, expected="BAD", compare="exact", path="error.code"
    )
    reply = WorkerErrorReply(ErrorCode.WORKER, "failed", reply_code="BAD", reply_message="x")
    worker = FakeWorker(outputs={"err": reply})
    results = check_mutant(
        config, case_file([*cases, error_case]), [worker], mutation="lower-vs-invariant"
    )
    assert results[0].error is None
    assert results[0].changed
    assert results[0].detected
    assert results[0].exit_code == 0
