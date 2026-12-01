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


@pytest.mark.parametrize(
    ("compare", "path", "fragment"),
    [
        ("ids", "ids", "everything not at `path` is ignored"),
        ("exact", None, "extra fields break it; numbers compare by value (1 == 1.0)"),
        ("json-subset", None, "extra data in the output is invisible"),
        ("tolerance", None, "slips through"),
        ("none", None, "only checks that the worker answered"),
        ("exact", "error.code", "the message never is; mutations do not apply"),
        ("exact", "a.b", "only the value at `a.b` is compared"),
    ],
)
def test_explain_shows_the_blind_spot(compare: str, path: str | None, fragment: str) -> None:
    case = Case(
        id="c",
        op="op",
        input={},
        expected=1,
        compare=compare,
        path=path,
        tolerance=0.1 if compare == "tolerance" else None,
    )
    spot = [line for line in render_case(case).splitlines() if line.startswith("blind spot:")]
    assert len(spot) == 1
    assert fragment in spot[0]


def test_explain_blind_spot_names_masked_keys() -> None:
    case = Case(
        id="c", op="op", input={}, expected=1, compare="exact", path="a", mask=("ts", "id")
    )
    spot = [line for line in render_case(case).splitlines() if line.startswith("blind spot:")]
    assert "masked keys ts, id are not compared" in spot[0]
    assert "booleans never equal numbers" in spot[0]
