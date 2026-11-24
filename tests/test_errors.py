from __future__ import annotations

from parity_harness.errors import EXIT_CODES, ErrorCode, ParityError


def test_exit_codes() -> None:
    assert EXIT_CODES[ErrorCode.DIVERGENCE] == 1
    assert EXIT_CODES[ErrorCode.CONFIG] == 2
    assert EXIT_CODES[ErrorCode.PROTOCOL] == 2
    assert EXIT_CODES[ErrorCode.WORKER] == 2
    assert EXIT_CODES[ErrorCode.VERSION] == 3
    assert EXIT_CODES[ErrorCode.INTERNAL] == 4


def test_error_string_names_context() -> None:
    error = ParityError(
        ErrorCode.DIVERGENCE,
        "values differ",
        case_id="tokenize-basic",
        worker_id="py",
    )
    text = str(error)
    assert "E_DIVERGENCE" in text
    assert "case=tokenize-basic" in text
    assert "worker=py" in text
