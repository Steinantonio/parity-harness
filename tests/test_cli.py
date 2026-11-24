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


def test_run_loads_example(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["run", "--config", "examples/tokenizer/parity.yaml"])
    captured = capsys.readouterr()
    assert "contract: tokenizer v1" in captured.out
    assert "cases:    5" in captured.out
    assert code == 4
