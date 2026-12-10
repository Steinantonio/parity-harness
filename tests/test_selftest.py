from __future__ import annotations

from parity_harness.selftest import run_selftest


def test_selftest_is_green() -> None:
    report = run_selftest()
    text = report.render_text()
    for name in (
        "known-pass",
        "known-fail",
        "mutant",
        "timeout",
        "bad-json",
        "out-of-order",
        "version-mismatch",
        "worker-encoding-not-forced",
    ):
        assert f"OK   {name}" in text
    assert "8/8 fixtures behaved as expected" in text
    assert report.ok
    assert report.exit_code == 0
