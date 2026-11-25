from __future__ import annotations

import pytest

from parity_harness.cases import Case
from parity_harness.cli import main
from parity_harness.explain import render_case


def test_explain_renders_a_case(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        ["explain", "tokenize-unicode", "--config", "examples/tokenizer/parity.yaml"]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "case: tokenize-unicode" in out
    assert "compare: exact" in out
    assert "expected:" in out


def test_explain_unknown_case_is_config_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(["explain", "nope", "--config", "examples/tokenizer/parity.yaml"])
    err = capsys.readouterr().err
    assert code == 2
    assert "unknown case" in err


def test_render_case_shows_tolerance_and_mask() -> None:
    case = Case(
        id="score",
        op="score",
        input={"text": "x"},
        expected={"score": 1},
        compare="tolerance",
        tolerance=0.01,
        mask=("latency",),
    )
    text = render_case(case)
    assert "tolerance: 0.01" in text
    assert "mask: latency" in text
