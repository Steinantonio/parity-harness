"""Run known fixtures and require the harness to produce known outcomes.

`parity selftest` is the harness proving itself. Every fixture declares an
expected outcome; a fixture that behaves differently is a harness bug (exit 4),
not a user error.

The fixtures are generated into a temporary directory, so the command works on
a clean checkout and on an installed package. Each fixture exercises a real
worker process, except `mutant`, which exercises the comparator against a
declared mutation.
"""

from __future__ import annotations

import sys
import tempfile
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from parity_harness.api import run as run_suite
from parity_harness.cases import Case, CaseFile
from parity_harness.config import (
    CasesConfig,
    Config,
    ContractConfig,
    ReportConfig,
    WorkerConfig,
)
from parity_harness.mutant import check_mutant
from parity_harness.supervisor import ProcessWorker

_TIMEOUT_SECONDS = 0.3

_WORKER_TEMPLATE = '''
import json
import re
import sys
import time

CONTRACT_VERSION = __VERSION__
SPLIT_RE = re.compile(r"[\\W_]+", re.UNICODE)


def tokenize(text):
    return [token for token in SPLIT_RE.split(text.lower()) if token]


def describe(request):
    return {
        "id": request["id"],
        "ok": True,
        "result": {
            "name": "__NAME__",
            "contractVersion": CONTRACT_VERSION,
            "capabilities": ["tokenize"],
        },
    }


def handle(request):
    if request.get("op") == "describe":
        return describe(request)
    case = request.get("case") or {}
__RUN__
    return {"id": request["id"], "ok": True, "output": tokenize(case.get("input", ""))}


def main():
__STDIO_ENCODING__
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        request = json.loads(line)
        response = handle(request)
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
'''

_STDIO_ENCODING = '    sys.stdin.reconfigure(encoding="utf-8")\n    sys.stdout.reconfigure(encoding="utf-8")'

_WORKER_SOURCES: dict[str, tuple[str, int, str, str]] = {
    "pass.py": ("pass", 1, "", _STDIO_ENCODING),
    "fail.py": (
        "fail",
        1,
        '    return {"id": request["id"], "ok": True, "output": ["wrong"]}',
        _STDIO_ENCODING,
    ),
    "sleep.py": ("sleep", 1, "    time.sleep(5)", _STDIO_ENCODING),
    "bad_json.py": (
        "bad-json",
        1,
        '    sys.stdout.write("not json\\n")\n    sys.stdout.flush()\n    return None',
        _STDIO_ENCODING,
    ),
    "out_of_order.py": (
        "out-of-order",
        1,
        '    return {"id": str(int(request["id"]) + 99), "ok": True, "output": ["late"]}',
        _STDIO_ENCODING,
    ),
    "version_two.py": ("version-two", 2, "", _STDIO_ENCODING),
    # Negative control for AC-001-10: never sets its own stdio encoding, so the harness
    # must let it fail instead of injecting PYTHONUTF8/PYTHONIOENCODING (ADR 0005).
    "naive.py": ("naive", 1, "", ""),
}

def _case_file(config: Config) -> CaseFile:
    return CaseFile(
        schema_version=1,
        contract_version=config.contract.version,
        cases=_CASES,
    )


_CASES: tuple[Case, ...] = (
    Case(
        id="selftest-unicode",
        op="tokenize",
        input="Ação crédito",
        expected=["ação", "crédito"],
        compare="exact",
    ),
    Case(
        id="selftest-basic",
        op="tokenize",
        input="Rotate the API key!",
        expected=["rotate", "the", "api", "key"],
        compare="exact",
    ),
)


@dataclass(frozen=True)
class FixtureResult:
    name: str
    ok: bool
    detail: str


@dataclass(frozen=True)
class SelftestReport:
    results: tuple[FixtureResult, ...]

    @property
    def ok(self) -> bool:
        return all(result.ok for result in self.results)

    @property
    def exit_code(self) -> int:
        return 0 if self.ok else 4

    def render_text(self) -> str:
        lines = [
            f"{'OK  ' if result.ok else 'FAIL'} {result.name}: {result.detail}"
            for result in self.results
        ]
        passed = sum(1 for result in self.results if result.ok)
        lines.append(f"selftest: {passed}/{len(self.results)} fixtures behaved as expected")
        return "\n".join(lines)


def _expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _write_sources(directory: Path) -> None:
    for filename, (name, version, run_body, stdio_encoding) in _WORKER_SOURCES.items():
        source = (
            _WORKER_TEMPLATE.replace("__NAME__", name)
            .replace("__VERSION__", str(version))
            .replace("__RUN__", run_body)
            .replace("__STDIO_ENCODING__", stdio_encoding)
        )
        (directory / filename).write_text(source, encoding="utf-8")


def _make_config(directory: Path, workers: tuple[WorkerConfig, ...]) -> Config:
    return Config(
        schema_version=1,
        contract=ContractConfig(name="selftest", version=1, source="inline"),
        workers=workers,
        cases=CasesConfig(file="cases.json"),
        report=ReportConfig(),
        path=directory,
    )


def _single_worker(
    directory: Path,
    filename: str,
    *,
    timeout: float = 5.0,
    env: Mapping[str, str] | None = None,
) -> tuple[Config, ProcessWorker]:
    worker_config = WorkerConfig(
        id="selftest",
        command=(sys.executable, str(directory / filename)),
        timeout=timeout,
        env=env or {},
    )
    config = _make_config(directory, (worker_config,))
    return config, ProcessWorker(worker_config, base_dir=directory)


def _fixture_known_pass(directory: Path) -> str:
    config, worker = _single_worker(directory, "pass.py")
    try:
        report = run_suite(config, _case_file(config), [worker], fail_fast=False)
    finally:
        worker.close()
    _expect(report.exit_code == 0, f"expected exit 0, got {report.exit_code}")
    _expect(report.ok, "report is not ok")
    _expect(
        len(report.comparisons) == len(_CASES),
        f"expected {len(_CASES)} comparisons, got {len(report.comparisons)}",
    )
    return f"{len(report.comparisons)} comparisons matched, exit 0"


def _fixture_known_fail(directory: Path) -> str:
    config, worker = _single_worker(directory, "fail.py")
    try:
        report = run_suite(config, _case_file(config), [worker], fail_fast=False)
    finally:
        worker.close()
    _expect(report.exit_code == 1, f"expected exit 1, got {report.exit_code}")
    _expect(
        any(comparison.status == "diverged" for comparison in report.comparisons),
        "no comparison diverged",
    )
    return "wrong output produced divergences, exit 1"


def _fixture_mutant(directory: Path) -> str:
    config, worker = _single_worker(directory, "pass.py")
    try:
        results = check_mutant(
            config, _case_file(config), [worker], mutation="lower-vs-invariant"
        )
    finally:
        worker.close()
    _expect(len(results) == 1, f"expected 1 mutant result, got {len(results)}")
    _expect(results[0].detected, "the accent-folding mutation was not detected")
    _expect(results[0].exit_code == 0, f"expected exit 0, got {results[0].exit_code}")
    return f"accent folding detected in {results[0].divergences} case(s), exit 0"


def _fixture_timeout(directory: Path) -> str:
    config, worker = _single_worker(
        directory, "sleep.py", timeout=_TIMEOUT_SECONDS
    )
    started = time.monotonic()
    try:
        report = run_suite(config, _case_file(config), [worker], fail_fast=False)
    finally:
        worker.close()
    elapsed = time.monotonic() - started
    _expect(report.exit_code == 2, f"expected exit 2, got {report.exit_code}")
    _expect(
        any(
            comparison.error_code == "E_WORKER"
            for comparison in report.comparisons
        ),
        "no E_WORKER comparison",
    )
    _expect(
        elapsed < _TIMEOUT_SECONDS + 2,
        f"timeout took {elapsed:.2f}s, expected under {_TIMEOUT_SECONDS + 2:.2f}s",
    )
    return f"worker killed after {elapsed:.2f}s, exit 2"


def _fixture_bad_json(directory: Path) -> str:
    config, worker = _single_worker(directory, "bad_json.py")
    try:
        report = run_suite(config, _case_file(config), [worker], fail_fast=False)
    finally:
        worker.close()
    _expect(report.exit_code == 2, f"expected exit 2, got {report.exit_code}")
    _expect(
        any(
            comparison.error_code == "E_PROTOCOL"
            for comparison in report.comparisons
        ),
        "no E_PROTOCOL comparison",
    )
    return "non-JSON stdout rejected, exit 2"


def _fixture_out_of_order(directory: Path) -> str:
    config, worker = _single_worker(directory, "out_of_order.py")
    try:
        report = run_suite(config, _case_file(config), [worker], fail_fast=False)
    finally:
        worker.close()
    _expect(report.exit_code == 2, f"expected exit 2, got {report.exit_code}")
    _expect(
        any(
            comparison.error_code == "E_PROTOCOL"
            for comparison in report.comparisons
        ),
        "no E_PROTOCOL comparison",
    )
    _expect(
        any(
            comparison.error is not None and "response id" in comparison.error
            for comparison in report.comparisons
        ),
        "protocol error does not name the response id",
    )
    return "response id mismatch rejected, exit 2"


def _fixture_version_mismatch(directory: Path) -> str:
    config, worker = _single_worker(directory, "version_two.py")
    try:
        report = run_suite(config, _case_file(config), [worker], fail_fast=False)
    finally:
        worker.close()
    _expect(report.exit_code == 3, f"expected exit 3, got {report.exit_code}")
    _expect(report.error_code == "E_VERSION", "error code is not E_VERSION")
    _expect(
        report.comparisons == [],
        "cases ran before the version gate",
    )
    return "contractVersion 2 rejected before any case, exit 3"


def _fixture_worker_encoding_not_forced(directory: Path) -> str:
    # The broken environment comes from the config, never from the ambient shell: an
    # ambient-only control passes vacuously on a UTF-8 locale (amendment 0001, §3).
    config, worker = _single_worker(
        directory,
        "naive.py",
        env={"PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"},
    )
    try:
        report = run_suite(config, _case_file(config), [worker], fail_fast=False)
    finally:
        worker.close()
    _expect(not report.ok, "a worker that never set its stdio encoding passed the suite")
    _expect(report.exit_code == 2, f"expected exit 2, got {report.exit_code}")
    _expect(
        any(
            comparison.status == "diverged" or comparison.error_code == "E_PROTOCOL"
            for comparison in report.comparisons
        ),
        "the failure is neither a divergence nor E_PROTOCOL",
    )
    return "worker without its own stdio encoding rejected, exit 2"


_FIXTURES = (
    ("known-pass", _fixture_known_pass),
    ("known-fail", _fixture_known_fail),
    ("mutant", _fixture_mutant),
    ("timeout", _fixture_timeout),
    ("bad-json", _fixture_bad_json),
    ("out-of-order", _fixture_out_of_order),
    ("version-mismatch", _fixture_version_mismatch),
    ("worker-encoding-not-forced", _fixture_worker_encoding_not_forced),
)


def run_selftest() -> SelftestReport:
    results: list[FixtureResult] = []
    with tempfile.TemporaryDirectory(prefix="parity-selftest-") as tmp:
        directory = Path(tmp)
        _write_sources(directory)
        for name, fixture in _FIXTURES:
            try:
                detail = fixture(directory)
                results.append(FixtureResult(name=name, ok=True, detail=detail))
            except Exception as exc:  # noqa: BLE001 - every failure is a fixture failure
                results.append(
                    FixtureResult(
                        name=name,
                        ok=False,
                        detail=f"{type(exc).__name__}: {exc}",
                    )
                )
    return SelftestReport(results=tuple(results))
