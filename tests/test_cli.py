from __future__ import annotations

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
    cases = load_cases("examples/tokenizer/cases.json", "exact").cases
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
