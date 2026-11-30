from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from parity_harness.cli import main


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "parity-harness" in capsys.readouterr().out


def test_doctor(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["doctor"])
    out = capsys.readouterr().out
    assert "python" in out.lower()
    assert code in {0, 2}


def test_run_example(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["run", "--config", "examples/tokenizer/parity.yaml"])
    captured = capsys.readouterr()
    assert "contract: tokenizer v1" in captured.out
    assert "OK" in captured.out
    assert "FAILED" not in captured.out
    assert code == 0


def test_mutant_example(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["mutant", "--config", "examples/tokenizer/parity.yaml"])
    out = capsys.readouterr().out
    assert "detected" in out
    assert "mutant: OK" in out
    assert code == 0


def test_selftest_command(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["selftest"])
    out = capsys.readouterr().out
    assert "7/7 fixtures behaved as expected" in out
    assert code == 0


def test_cli_run_matches_library_report(
    capsys: pytest.CaptureFixture[str],
) -> None:
    from parity_harness.api import run as api_run
    from parity_harness.cases import load_cases
    from parity_harness.config import load_config
    from parity_harness.supervisor import ProcessWorker

    config = load_config("examples/tokenizer/parity.yaml")
    cases = load_cases("examples/tokenizer/cases.json", "exact")
    workers = [
        ProcessWorker(worker, base_dir=config.path.parent)
        for worker in config.workers
    ]
    try:
        report = api_run(config, cases, workers)
    finally:
        for worker in workers:
            worker.close()

    code = main(["run", "--config", "examples/tokenizer/parity.yaml"])
    out = capsys.readouterr().out
    assert code == report.exit_code
    assert out.strip() == report.render_text()


def test_cli_json_report_to_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    import json

    code = main(
        ["run", "--config", "examples/tokenizer/parity.yaml", "--report", "json"]
    )
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["ok"] is True
    assert payload["exitCode"] == 0


def test_cli_multiple_formats_require_output_dir(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(
        [
            "run",
            "--config",
            "examples/tokenizer/parity.yaml",
            "--report",
            "json",
            "--report",
            "junit",
        ]
    )
    err = capsys.readouterr().err
    assert code == 2
    assert "--output-dir" in err


def test_cli_writes_all_report_files(
    tmp_path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(
        [
            "run",
            "--config",
            "examples/tokenizer/parity.yaml",
            "--report",
            "json",
            "--report",
            "junit",
            "--report",
            "sarif",
            "--output-dir",
            str(tmp_path),
        ]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert (tmp_path / "report.json").is_file()
    assert (tmp_path / "report.junit.xml").is_file()
    assert (tmp_path / "report.sarif").is_file()
    assert "wrote" in out


def _example_copy(tmp_path: Path, mutate) -> str:
    target = tmp_path / "tokenizer"
    shutil.copytree("examples/tokenizer", target)
    cases_path = target / "cases.json"
    data = json.loads(cases_path.read_text(encoding="utf-8"))
    mutate(data)
    cases_path.write_text(json.dumps(data), encoding="utf-8", newline="\n")
    return str(target / "parity.yaml")


def _skip_all(data: dict) -> None:
    for case in data["cases"]:
        case["status"] = "skipped"
        case["reason"] = "not ready"


def _skip_one(data: dict) -> None:
    data["cases"][0]["status"] = "skipped"
    data["cases"][0]["reason"] = "not ready"


def test_run_gates_cases_contract_version(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _example_copy(tmp_path, lambda data: data.update(contractVersion=2))
    code = main(["run", "--config", config, "--report", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 3
    assert payload["casesContractVersion"] == 2
    assert "cases=2" in payload["errors"][0]
    assert payload["comparisons"] == []


def test_gate_exits_three_on_cases_version_mismatch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _example_copy(tmp_path, lambda data: data.update(contractVersion=2))
    code = main(["gate", "--config", config])
    assert code == 3
    assert "cases=2" in capsys.readouterr().err


def test_run_all_skipped_is_config_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _example_copy(tmp_path, _skip_all)
    code = main(["run", "--config", config])
    out = capsys.readouterr().out
    assert code == 2
    assert "no case was executed" in out
    assert "FAILED" in out


def test_run_prints_skip_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _example_copy(tmp_path, _skip_one)
    code = main(["run", "--config", config, "--report", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["comparisons"][0]["reason"] == "not ready"
    code = main(["run", "--config", config])
    assert "not ready" in capsys.readouterr().out


def test_mutant_on_red_baseline_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def break_case(data: dict) -> None:
        data["cases"][0]["expected"] = ["definitely", "wrong"]

    config = _example_copy(tmp_path, break_case)
    code = main(["mutant", "--config", config, "--mutation", "duplicate-last"])
    out = capsys.readouterr().out
    assert code == 2
    assert "baseline is not green" in out
    assert "mutant: FAILED" in out


def _set_case_field(key: str, value: object):
    def mutate(data: dict) -> None:
        data["cases"][0][key] = value

    return mutate


@pytest.mark.parametrize(
    ("key", "value"),
    [("compare", ["exact"]), ("status", {}), ("source", []), ("path", "")],
)
def test_malformed_case_values_exit_two(
    tmp_path, capsys: pytest.CaptureFixture[str], key: str, value: object
) -> None:
    config = _example_copy(tmp_path, _set_case_field(key, value))
    assert main(["run", "--config", config]) == 2
    assert "Traceback" not in capsys.readouterr().err


def test_compare_none_with_expected_exits_two(tmp_path) -> None:
    config = _example_copy(tmp_path, _set_case_field("compare", "none"))
    assert main(["run", "--config", config]) == 2


def _bump_cases_version(data: dict) -> None:
    data["contractVersion"] = 2


def test_cases_version_mismatch_exits_three_for_run_and_mutant(tmp_path) -> None:
    config = _example_copy(tmp_path, _bump_cases_version)
    assert main(["run", "--config", config]) == 3
    assert main(["mutant", "--config", config]) == 3


def test_unexpected_exception_exits_four_as_internal_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import parity_harness.cli as cli

    def boom() -> int:
        raise RuntimeError("kaput")

    monkeypatch.setattr(cli, "_selftest", boom)
    assert main(["selftest"]) == 4
    err = capsys.readouterr().err
    assert "E_INTERNAL: RuntimeError: kaput" in err
    assert "harness bug" in err
    assert "Traceback" not in err


def test_keyboard_interrupt_exits_130(monkeypatch: pytest.MonkeyPatch) -> None:
    import parity_harness.cli as cli

    def interrupted() -> int:
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "_selftest", interrupted)
    assert main(["selftest"]) == 130


def test_nan_in_report_difference_is_rejected() -> None:
    from parity_harness.compare import Difference
    from parity_harness.report import Comparison, Report

    report = Report(
        contract="c",
        contract_version=1,
        comparisons=[
            Comparison("a", "w", "diverged", difference=Difference("a", "value", 1, float("nan")))
        ],
    )
    with pytest.raises(ValueError):
        report.to_json()
