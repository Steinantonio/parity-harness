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
    code = main(["run", "--config", "examples/tokenizer/parity.yaml", "--yes"])
    captured = capsys.readouterr()
    assert "contract: tokenizer v1" in captured.out
    assert "OK" in captured.out
    assert "FAILED" not in captured.out
    assert code == 0


def test_mutant_example(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["mutant", "--config", "examples/tokenizer/parity.yaml", "--yes"])
    out = capsys.readouterr().out
    assert "detected" in out
    assert "mutant: OK" in out
    assert code == 0


def test_selftest_command(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["selftest"])
    out = capsys.readouterr().out
    assert "8/8 fixtures behaved as expected" in out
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

    code = main(["run", "--config", "examples/tokenizer/parity.yaml", "--yes"])
    out = capsys.readouterr().out
    assert code == report.exit_code
    assert out.strip() == report.render_text()


def test_cli_json_report_to_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    import json

    code = main(
        ["run", "--config", "examples/tokenizer/parity.yaml", "--report", "json", "--yes"]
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
            "--yes",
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
            "--yes",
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
    code = main(["run", "--config", config, "--report", "json", "--yes"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 3
    assert payload["casesContractVersion"] == 2
    assert "cases=2" in payload["errors"][0]
    assert payload["comparisons"] == []


def test_gate_exits_three_on_cases_version_mismatch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _example_copy(tmp_path, lambda data: data.update(contractVersion=2))
    code = main(["gate", "--config", config, "--yes"])
    assert code == 3
    assert "cases=2" in capsys.readouterr().err


def test_run_all_skipped_is_config_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _example_copy(tmp_path, _skip_all)
    code = main(["run", "--config", config, "--yes"])
    out = capsys.readouterr().out
    assert code == 2
    assert "no case was executed" in out
    assert "FAILED" in out


def test_run_prints_skip_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _example_copy(tmp_path, _skip_one)
    code = main(["run", "--config", config, "--report", "json", "--yes"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["comparisons"][0]["reason"] == "not ready"
    code = main(["run", "--config", config, "--yes"])
    assert "not ready" in capsys.readouterr().out


def test_mutant_on_red_baseline_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def break_case(data: dict) -> None:
        data["cases"][0]["expected"] = ["definitely", "wrong"]

    config = _example_copy(tmp_path, break_case)
    code = main(["mutant", "--config", config, "--mutation", "duplicate-last", "--yes"])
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
    assert main(["run", "--config", config, "--yes"]) == 2
    assert "Traceback" not in capsys.readouterr().err


def test_compare_none_with_expected_exits_two(tmp_path) -> None:
    config = _example_copy(tmp_path, _set_case_field("compare", "none"))
    assert main(["run", "--config", config, "--yes"]) == 2


def _bump_cases_version(data: dict) -> None:
    data["contractVersion"] = 2


def test_cases_version_mismatch_exits_three_for_run_and_mutant(tmp_path) -> None:
    config = _example_copy(tmp_path, _bump_cases_version)
    assert main(["run", "--config", config, "--yes"]) == 3
    assert main(["mutant", "--config", config, "--yes"]) == 3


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


# -- Trust boundary (constitution art. 10, Q-07, I-07) ---------------------------


def _marker_config(tmp_path: Path) -> tuple[str, Path]:
    """A config whose worker would leave a marker file if it were ever started."""
    marker = tmp_path / "started.txt"
    (tmp_path / "worker.py").write_text(
        f"open({str(marker)!r}, 'w').close()\n", encoding="utf-8", newline="\n"
    )
    (tmp_path / "contract.md").write_text("# t\n", encoding="utf-8", newline="\n")
    (tmp_path / "cases.json").write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "contractVersion": 1,
                "cases": [{"id": "c1", "op": "noop", "input": {}, "expected": 1, "compare": "exact"}],
            }
        ),
        encoding="utf-8",
        newline="\n",
    )
    (tmp_path / "parity.yaml").write_text(
        "schemaVersion: 1\n"
        "contract:\n  name: t\n  version: 1\n  source: contract.md\n"
        "workers:\n  - id: alpha\n    command: [python, worker.py]\n"
        "  - id: beta\n    command: [python, worker.py]\n"
        "cases:\n  file: cases.json\n",
        encoding="utf-8",
        newline="\n",
    )
    return str(tmp_path / "parity.yaml"), marker


@pytest.mark.parametrize("command", ["run", "gate", "mutant"])
def test_no_yes_and_no_tty_refuses_without_starting_workers(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], command: str
) -> None:
    config, marker = _marker_config(tmp_path)
    code = main([command, "--config", config])
    captured = capsys.readouterr()
    assert code == 2
    assert "worker alpha: " in captured.err
    assert "worker beta: " in captured.err
    assert "worker.py" in captured.err
    assert "(cwd: " in captured.err
    assert "refusing to run worker commands without confirmation" in captured.err
    assert "--yes" in captured.err
    assert captured.out == ""
    assert not marker.exists()


def test_yes_prints_commands_to_stderr_and_keeps_stdout_json(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(
        ["run", "--config", "examples/tokenizer/parity.yaml", "--report", "json", "--yes"]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "worker " in captured.err
    assert "(cwd: " in captured.err
    assert json.loads(captured.out)["ok"] is True


def _interactive(monkeypatch: pytest.MonkeyPatch, answer: str) -> list[str]:
    import sys

    monkeypatch.setattr(sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(sys.stderr, "isatty", lambda: True, raising=False)
    prompts: list[str] = []

    def fake_input(*_args: object) -> str:
        prompts.append(answer)
        return answer

    monkeypatch.setattr("builtins.input", fake_input)
    return prompts


def test_interactive_accept_runs(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    prompts = _interactive(monkeypatch, "Y")
    code = main(["run", "--config", "examples/tokenizer/parity.yaml"])
    captured = capsys.readouterr()
    assert code == 0
    assert prompts == ["Y"]
    assert "worker command(s)? [y/N]" in captured.err
    assert "contract: tokenizer v1" in captured.out


@pytest.mark.parametrize("answer", ["", "n", "no"])
def test_interactive_decline_exits_two(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answer: str,
) -> None:
    config, marker = _marker_config(tmp_path)
    _interactive(monkeypatch, answer)
    code = main(["run", "--config", config])
    assert code == 2
    assert "worker commands not approved" in capsys.readouterr().err
    assert not marker.exists()


def _config_copy(tmp_path: Path, report_block: str) -> Path:
    target = tmp_path / "tokenizer"
    shutil.copytree("examples/tokenizer", target)
    config = target / "parity.yaml"
    text = config.read_text(encoding="utf-8").replace("report:\n  formats: [text]\n", report_block)
    config.write_text(text, encoding="utf-8", newline="\n")
    return config


def test_run_uses_report_formats_from_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _config_copy(tmp_path, "report:\n  formats: [json]\n")
    code = main(["run", "--config", str(config), "--yes"])
    assert code == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True


def test_run_writes_report_output_relative_to_config_dir(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _config_copy(tmp_path, "report:\n  formats: [json, junit]\n  output: out\n")
    code = main(["run", "--config", str(config), "--yes"])
    assert code == 0
    assert (config.parent / "out" / "report.json").is_file()
    assert (config.parent / "out" / "report.junit.xml").is_file()
    assert "wrote" in capsys.readouterr().out


def test_flags_override_report_config(tmp_path: Path) -> None:
    config = _config_copy(tmp_path, "report:\n  formats: [json]\n  output: out\n")
    flag_dir = tmp_path / "flag"
    code = main(
        [
            "run",
            "--config",
            str(config),
            "--report",
            "junit",
            "--output-dir",
            str(flag_dir),
            "--yes",
        ]
    )
    assert code == 0
    assert (flag_dir / "report.junit.xml").is_file()
    assert not (flag_dir / "report.json").exists()
    assert not (config.parent / "out").exists()


def test_config_with_many_formats_and_no_output_is_config_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _config_copy(tmp_path, "report:\n  formats: [json, junit]\n")
    code = main(["run", "--config", str(config), "--yes"])
    assert code == 2
    assert "--output-dir" in capsys.readouterr().err


def test_sarif_report_has_physical_location_and_validates(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from jsonschema import Draft4Validator, FormatChecker

    def break_one(data: dict) -> None:
        data["cases"][0]["expected"] = ["definitely", "wrong"]

    config = _example_copy(tmp_path, break_one)
    cases_path = tmp_path / "tokenizer" / "cases.json"
    cases_path.write_text(
        json.dumps(json.loads(cases_path.read_text(encoding="utf-8")), indent=2),
        encoding="utf-8",
        newline="\n",
    )
    monkeypatch.chdir(tmp_path)
    code = main(["run", "--config", config, "--report", "sarif", "--yes"])
    assert code == 1
    payload = json.loads(capsys.readouterr().out)
    physical = payload["runs"][0]["results"][0]["locations"][0]["physicalLocation"]
    assert physical["artifactLocation"]["uri"] == "tokenizer/cases.json"
    assert physical["region"]["startLine"] > 1
    schema_path = Path(__file__).parent / "schemas" / "sarif-schema-2.1.0.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft4Validator(schema, format_checker=FormatChecker())
    assert list(validator.iter_errors(payload)) == []


def test_max_payload_makes_oversized_response_a_protocol_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(
        ["run", "--config", "examples/tokenizer/parity.yaml", "--max-payload", "64", "--yes"]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "E_PROTOCOL" in captured.out + captured.err
    assert "longer than 64 bytes" in captured.out + captured.err


@pytest.mark.parametrize("value", ["0", "-5", "abc"])
def test_max_payload_must_be_a_positive_integer(value: str) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["run", "--max-payload", value])
    assert exc.value.code == 2


def test_doctor_with_valid_config_checks_workers(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(["doctor", "--config", "examples/tokenizer/parity.yaml"])
    out = capsys.readouterr().out
    assert code == 0
    assert "OK   worker " in out
    assert " command:" in out


def test_doctor_names_a_missing_executable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _config_copy(tmp_path, "report:\n  formats: [text]\n")
    text = config.read_text(encoding="utf-8").replace("python", "no-such-interpreter-xyz", 1)
    config.write_text(text, encoding="utf-8", newline="\n")
    code = main(["doctor", "--config", str(config)])
    out = capsys.readouterr().out
    assert code == 2
    assert "FAIL worker" in out
    assert "no-such-interpreter-xyz" in out


def test_doctor_reports_bad_config_as_fail(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["doctor", "--config", str(tmp_path / "missing.yaml")])
    assert code == 2
    assert "FAIL config" in capsys.readouterr().out


def test_doctor_console_encoding_is_informational(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(["doctor"])
    out = capsys.readouterr().out
    assert code == 0
    assert "INFO console encoding:" in out
    assert "stdout-utf8" not in out


def test_doctor_reports_inherited_encoding_vars(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTHONUTF8", "1")
    monkeypatch.setenv("PYTHONIOENCODING", "cp1252")
    assert main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert "INFO inherited encoding env: PYTHONUTF8=1 PYTHONIOENCODING=cp1252" in out

    for name in ("PYTHONUTF8", "PYTHONIOENCODING"):
        monkeypatch.delenv(name, raising=False)
    assert main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert "INFO inherited encoding env: none" in out


def _worker_env_config(tmp_path: Path) -> Path:
    config = _config_copy(tmp_path, "report:\n  formats: [text]\n")
    text = config.read_text(encoding="utf-8").replace(
        "    command: [python, workers/python/worker.py]\n",
        "    command: [python, workers/python/worker.py]\n"
        "    env:\n      ZED: \"1\"\n      NODE_OPTIONS: --require x.js\n",
        1,
    )
    config.write_text(text, encoding="utf-8", newline="\n")
    return config


def test_approval_list_shows_executable_and_sorted_env(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _worker_env_config(tmp_path)
    code = main(["run", "--config", str(config)])
    err = capsys.readouterr().err
    assert code == 2
    assert "  executable: " in err
    assert err.index("  env NODE_OPTIONS=--require x.js") < err.index("  env ZED=1")


def test_approval_list_flags_a_missing_executable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _config_copy(tmp_path, "report:\n  formats: [text]\n")
    text = config.read_text(encoding="utf-8").replace("[python,", "[no-such-interpreter-xyz,", 1)
    config.write_text(text, encoding="utf-8", newline="\n")
    main(["run", "--config", str(config)])
    assert "  executable: NOT FOUND" in capsys.readouterr().err


def test_report_flag_ignores_config_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _config_copy(tmp_path, "report:\n  formats: [junit]\n  output: out\n")
    code = main(["run", "--config", str(config), "--report", "json", "--yes"])
    assert code == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert not (config.parent / "out").exists()


def test_output_dir_alone_uses_config_formats(tmp_path: Path) -> None:
    config = _config_copy(tmp_path, "report:\n  formats: [json]\n  output: out\n")
    flag_dir = tmp_path / "flag"
    code = main(["run", "--config", str(config), "--output-dir", str(flag_dir), "--yes"])
    assert code == 0
    assert (flag_dir / "report.json").is_file()
    assert not (config.parent / "out").exists()


def test_many_config_formats_fail_before_any_worker_is_approved(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _config_copy(tmp_path, "report:\n  formats: [json, junit]\n")
    code = main(["run", "--config", str(config), "--yes"])
    err = capsys.readouterr().err
    assert code == 2
    assert "--output-dir" in err
    assert "worker py:" not in err


def test_missing_stdin_is_non_interactive(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import sys

    monkeypatch.setattr(sys, "stdin", None)
    code = main(["run", "--config", "examples/tokenizer/parity.yaml"])
    assert code == 2
    assert "refusing to run worker commands without confirmation" in capsys.readouterr().err


def test_max_payload_above_one_gib_is_rejected() -> None:
    with pytest.raises(SystemExit) as exc:
        main(["run", "--max-payload", str(1024**3 + 1)])
    assert exc.value.code == 2


def test_doctor_does_not_find_a_command_only_in_the_harness_cwd(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    import os

    config = _config_copy(tmp_path, "report:\n  formats: [text]\n")
    text = config.read_text(encoding="utf-8").replace("[python,", "[only-here,", 1)
    config.write_text(text, encoding="utf-8", newline="\n")
    cwd = tmp_path / "harness"
    cwd.mkdir()
    planted = cwd / ("only-here.exe" if os.name == "nt" else "only-here")
    planted.write_bytes(b"")
    planted.chmod(0o755)
    monkeypatch.chdir(cwd)
    code = main(["doctor", "--config", str(config)])
    assert code == 2
    assert "FAIL worker py command: executable not found: only-here" in capsys.readouterr().out


def test_sarif_artifact_uri_is_percent_encoded(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from jsonschema import Draft4Validator, FormatChecker

    target = tmp_path / "my dir#1"
    shutil.copytree("examples/tokenizer", target)
    cases_path = target / "cases.json"
    data = json.loads(cases_path.read_text(encoding="utf-8"))
    data["cases"][0]["expected"] = ["definitely", "wrong"]
    cases_path.write_text(json.dumps(data, indent=2), encoding="utf-8", newline="\n")
    monkeypatch.chdir(tmp_path)
    code = main(["run", "--config", "my dir#1/parity.yaml", "--report", "sarif", "--yes"])
    assert code == 1
    payload = json.loads(capsys.readouterr().out)
    physical = payload["runs"][0]["results"][0]["locations"][0]["physicalLocation"]
    assert physical["artifactLocation"]["uri"] == "my%20dir%231/cases.json"
    schema_path = Path(__file__).parent / "schemas" / "sarif-schema-2.1.0.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft4Validator(schema, format_checker=FormatChecker())
    assert list(validator.iter_errors(payload)) == []
