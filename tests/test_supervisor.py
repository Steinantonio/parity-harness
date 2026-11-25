from __future__ import annotations

import sys
from pathlib import Path

import pytest

from parity_harness.cases import Case
from parity_harness.config import WorkerConfig
from parity_harness.errors import ErrorCode, ParityError
from parity_harness.supervisor import ProcessWorker

FIXTURES = Path(__file__).resolve().parent / "fixtures"
ROOT = Path(__file__).resolve().parents[1]


def sample_case() -> Case:
    return Case(
        id="tokenize-unicode",
        op="tokenize",
        input="Ação crédito",
        expected=["ação", "crédito"],
        compare="exact",
    )


def test_describe_and_run_unicode() -> None:
    config = WorkerConfig(
        id="py",
        command=(sys.executable, str(ROOT / "examples" / "tokenizer" / "workers" / "python" / "worker.py")),
        timeout=5,
    )
    worker = ProcessWorker(config, base_dir=ROOT)
    try:
        description = worker.describe()
        assert description.name == "py"
        assert description.contract_version == 1
        assert worker.run(sample_case()) == ["ação", "crédito"]
    finally:
        worker.close()


def test_timeout_kills_worker() -> None:
    config = WorkerConfig(
        id="sleep",
        command=(sys.executable, str(FIXTURES / "sleep_worker.py")),
        timeout=0.2,
    )
    worker = ProcessWorker(config, base_dir=FIXTURES)
    try:
        worker.describe()
        with pytest.raises(ParityError) as exc:
            worker.run(sample_case())
        assert exc.value.code == ErrorCode.WORKER
        assert "timed out" in str(exc.value)
    finally:
        worker.close()


def test_bad_json_is_protocol_error() -> None:
    config = WorkerConfig(
        id="bad",
        command=(sys.executable, str(FIXTURES / "bad_worker.py")),
        timeout=2,
    )
    worker = ProcessWorker(config, base_dir=FIXTURES)
    try:
        worker.describe()
        with pytest.raises(ParityError) as exc:
            worker.run(sample_case())
        assert exc.value.code == ErrorCode.PROTOCOL
    finally:
        worker.close()


def test_crash_is_worker_error() -> None:
    config = WorkerConfig(
        id="crash",
        command=(sys.executable, str(FIXTURES / "crash_worker.py")),
        timeout=2,
    )
    worker = ProcessWorker(config, base_dir=FIXTURES)
    try:
        with pytest.raises(ParityError) as exc:
            worker.describe()
        assert exc.value.code == ErrorCode.WORKER
    finally:
        worker.close()
