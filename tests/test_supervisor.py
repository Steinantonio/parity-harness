from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

from parity_harness.cases import Case
from parity_harness.config import WorkerConfig
from parity_harness.errors import ErrorCode, ParityError, WorkerErrorReply
from parity_harness import supervisor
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


# -- Phase 2 hardening ---------------------------------------------------------


def mode_worker(tmp_path: Path, mode: str, timeout: float = 2, **env: str) -> ProcessWorker:
    config = WorkerConfig(
        id="mode",
        command=(sys.executable, str(FIXTURES / "mode_worker.py")),
        timeout=timeout,
        env={
            "PARITY_FIXTURE_MODE": mode,
            "PARITY_FIXTURE_LOG": str(tmp_path / "log.txt"),
            **env,
        },
    )
    return ProcessWorker(config, base_dir=FIXTURES)


def fixture_log(tmp_path: Path) -> list[str]:
    path = tmp_path / "log.txt"
    return path.read_text(encoding="utf-8").split() if path.exists() else []


def pid_alive(pid: int) -> bool:
    if os.name == "nt":
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        kernel32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel32.OpenProcess(0x1000, 0, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_uint32()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel32.CloseHandle(handle)
        return code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def run_expecting(worker: ProcessWorker, code: ErrorCode) -> ParityError:
    try:
        worker.describe()
        with pytest.raises(ParityError) as exc:
            worker.run(sample_case())
    finally:
        worker.close()
    assert exc.value.code == code
    return exc.value


def test_orphan_grandchild_is_killed_within_timeout(tmp_path: Path) -> None:
    pidfile = tmp_path / "grandchild.pid"
    worker = mode_worker(tmp_path, "orphan", timeout=1, PARITY_FIXTURE_PIDFILE=str(pidfile))
    started = time.monotonic()
    error = run_expecting(worker, ErrorCode.WORKER)
    elapsed = time.monotonic() - started
    assert "timed out" in str(error)
    assert elapsed < 3
    pid = int(pidfile.read_text())
    deadline = time.monotonic() + 2
    while pid_alive(pid) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not pid_alive(pid)


def test_invalid_utf8_is_protocol_error(tmp_path: Path) -> None:
    started = time.monotonic()
    error = run_expecting(mode_worker(tmp_path, "bad_utf8"), ErrorCode.PROTOCOL)
    assert "UTF-8" in str(error)
    assert time.monotonic() - started < 1.5


def test_oversize_line_is_protocol_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(supervisor, "MAX_LINE_BYTES", 1000)
    error = run_expecting(mode_worker(tmp_path, "oversize"), ErrorCode.PROTOCOL)
    assert "longer than" in str(error)


@pytest.mark.parametrize("mode", ["nan", "error_string", "ok_not_bool", "int_id"])
def test_invalid_response_shape_is_protocol_error(tmp_path: Path, mode: str) -> None:
    run_expecting(mode_worker(tmp_path, mode), ErrorCode.PROTOCOL)


@pytest.mark.parametrize("version", ["1.9", '"1"', "true"])
def test_invalid_contract_version_is_protocol_error(tmp_path: Path, version: str) -> None:
    worker = mode_worker(tmp_path, "ok", PARITY_FIXTURE_VERSION=version)
    try:
        with pytest.raises(ParityError) as exc:
            worker.describe()
    finally:
        worker.close()
    assert exc.value.code == ErrorCode.PROTOCOL


def test_worker_level_error_is_not_fatal(tmp_path: Path) -> None:
    worker = mode_worker(tmp_path, "worker_error")
    try:
        worker.describe()
        for _ in range(2):
            with pytest.raises(ParityError) as exc:
                worker.run(sample_case())
            assert exc.value.code == ErrorCode.WORKER
            assert "nope" in str(exc.value)
    finally:
        worker.close()
    assert fixture_log(tmp_path) == ["start", "describe"]


def test_timeout_restarts_worker_and_redescribes(tmp_path: Path) -> None:
    marker = tmp_path / "marker"
    worker = mode_worker(tmp_path, "hang_once", timeout=0.5, PARITY_FIXTURE_MARKER=str(marker))
    try:
        worker.describe()
        with pytest.raises(ParityError) as exc:
            worker.run(sample_case())
        assert exc.value.code == ErrorCode.WORKER
        assert worker.run(sample_case()) == "Ação crédito"
    finally:
        worker.close()
    assert fixture_log(tmp_path) == ["start", "describe", "start", "describe"]


def test_restart_with_changed_contract_version_is_protocol_error(tmp_path: Path) -> None:
    marker = tmp_path / "marker"
    worker = mode_worker(tmp_path, "hang_once", timeout=0.5, PARITY_FIXTURE_MARKER=str(marker))
    try:
        worker.describe()
        with pytest.raises(ParityError):
            worker.run(sample_case())
        worker.config.env["PARITY_FIXTURE_VERSION"] = "2"  # type: ignore[index]
        with pytest.raises(ParityError) as exc:
            worker.run(sample_case())
        assert exc.value.code == ErrorCode.PROTOCOL
        assert "contractVersion" in str(exc.value)
    finally:
        worker.close()


def test_worker_is_abandoned_after_max_restarts(tmp_path: Path) -> None:
    worker = mode_worker(tmp_path, "hang", timeout=0.3)
    try:
        worker.describe()
        for _ in range(supervisor.MAX_RESTARTS + 1):
            with pytest.raises(ParityError) as exc:
                worker.run(sample_case())
            assert "timed out" in str(exc.value)
        starts = fixture_log(tmp_path).count("start")
        with pytest.raises(ParityError) as exc:
            worker.run(sample_case())
        assert exc.value.code == ErrorCode.WORKER
        assert exc.value.message.startswith(
            "worker mode abandoned after 3 restarts; first failure: worker mode timed out after 0.3s"
        )
        assert fixture_log(tmp_path).count("start") == starts == 4
    finally:
        worker.close()


def test_ansi_sequences_are_stripped_from_hint(tmp_path: Path) -> None:
    error = run_expecting(mode_worker(tmp_path, "ansi"), ErrorCode.WORKER)
    assert error.hint is not None
    assert "\x1b" not in error.hint
    assert "red done" in error.hint


# -- Phase 2 review fixes -------------------------------------------------------


def test_unread_stdin_with_large_input_times_out(tmp_path: Path) -> None:
    worker = mode_worker(tmp_path, "noread", timeout=1)
    big = Case(id="big", op="tokenize", input="x" * (2 * 1024 * 1024), expected=None, compare="none")
    started = time.monotonic()
    try:
        worker.describe()
        with pytest.raises(ParityError) as exc:
            worker.run(big)
    finally:
        worker.close()
    assert exc.value.code == ErrorCode.WORKER
    assert "timed out" in str(exc.value)
    assert time.monotonic() - started < 3


@pytest.mark.parametrize("mode", ["inf", "surrogate", "surrogate_key", "surrogate_error"])
def test_non_finite_and_lone_surrogate_are_protocol_errors(tmp_path: Path, mode: str) -> None:
    run_expecting(mode_worker(tmp_path, mode), ErrorCode.PROTOCOL)


def test_cwd_that_does_not_exist_is_config_error(tmp_path: Path) -> None:
    config = WorkerConfig(
        id="cwd", command=(sys.executable, str(FIXTURES / "mode_worker.py")), cwd="missing-dir", timeout=2
    )
    worker = ProcessWorker(config, base_dir=tmp_path)
    try:
        with pytest.raises(ParityError) as exc:
            worker.describe()
    finally:
        worker.close()
    assert exc.value.code == ErrorCode.CONFIG
    assert exc.value.message.startswith("worker cwd cwd not found:")


def test_missing_executable_is_command_not_found(tmp_path: Path) -> None:
    worker = ProcessWorker(WorkerConfig(id="gone", command=("parity-no-such-binary-xyz",)), base_dir=tmp_path)
    try:
        with pytest.raises(ParityError) as exc:
            worker.describe()
    finally:
        worker.close()
    assert exc.value.code == ErrorCode.WORKER
    assert "command not found" in str(exc.value)


def test_popen_value_error_is_worker_error(tmp_path: Path) -> None:
    config = WorkerConfig(
        id="bad-env", command=(sys.executable, "-c", "pass"), env={"A=B": "x"}, timeout=2
    )
    worker = ProcessWorker(config, base_dir=tmp_path)
    try:
        with pytest.raises(ParityError) as exc:
            worker.describe()
    finally:
        worker.close()
    assert exc.value.code == ErrorCode.WORKER
    assert "could not start" in str(exc.value)


def test_unsolicited_output_is_attributed_to_previous_request(tmp_path: Path) -> None:
    worker = mode_worker(tmp_path, "stray")
    try:
        worker.describe()
        assert worker.run(sample_case()) == "Ação crédito"
        # Wait for the condition, not a fixed time: the stray line must be queued
        # before the next request, otherwise this test would depend on scheduling.
        deadline = time.monotonic() + 10
        while worker._responses.empty():
            assert time.monotonic() < deadline, "stray line never reached the reader"
            time.sleep(0.01)
        with pytest.raises(ParityError) as exc:
            worker.run(sample_case())
        assert exc.value.code == ErrorCode.PROTOCOL
        assert "unsolicited output after the response to request 2" in str(exc.value)
        assert worker.run(sample_case()) == "Ação crédito"
    finally:
        worker.close()
    assert fixture_log(tmp_path) == ["start", "describe", "start", "describe"]


def test_huge_stderr_without_newline_is_bounded(tmp_path: Path) -> None:
    started = time.monotonic()
    error = run_expecting(mode_worker(tmp_path, "stderr_blob", timeout=5), ErrorCode.WORKER)
    assert time.monotonic() - started < 4
    assert error.hint is not None
    assert len(error.hint) < 20 * (supervisor.STDERR_ENTRY_CHARS + 3) + 20


def test_stderr_hint_is_identical_across_runs(tmp_path: Path) -> None:
    hints = []
    for index in range(2):
        run_dir = tmp_path / str(index)
        run_dir.mkdir()
        error = run_expecting(mode_worker(run_dir, "stderr_bad"), ErrorCode.PROTOCOL)
        hints.append(error.hint)
    assert hints[0] == hints[1]
    assert hints[0] is not None and hints[0].endswith("line14")


def test_restart_with_changed_name_is_protocol_error(tmp_path: Path) -> None:
    marker = tmp_path / "marker"
    worker = mode_worker(tmp_path, "hang_once", timeout=0.5, PARITY_FIXTURE_MARKER=str(marker))
    try:
        worker.describe()
        with pytest.raises(ParityError):
            worker.run(sample_case())
        worker.config.env["PARITY_FIXTURE_NAME"] = "other"  # type: ignore[index]
        with pytest.raises(ParityError) as exc:
            worker.run(sample_case())
        assert exc.value.code == ErrorCode.PROTOCOL
        assert "description changed" in str(exc.value)
    finally:
        worker.close()


def test_ok_false_reply_is_a_typed_worker_error_reply(tmp_path: Path) -> None:
    worker = mode_worker(tmp_path, "worker_error")
    try:
        worker.describe()
        with pytest.raises(WorkerErrorReply) as exc:
            worker.run(sample_case())
    finally:
        worker.close()
    assert exc.value.code == ErrorCode.WORKER
    assert exc.value.reply_code == "E_X"
    assert exc.value.reply_message == "nope"
    assert "failed: E_X: nope" in str(exc.value)


def _fake_executable(directory: Path, name: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (name + (".exe" if os.name == "nt" else ""))
    path.write_bytes(b"")
    path.chmod(0o755)
    return path


def test_resolve_executable_uses_worker_path_not_the_harness_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    planted_dir = tmp_path / "harness_cwd"
    _fake_executable(planted_dir, "tool")
    real = _fake_executable(tmp_path / "bin", "tool")
    monkeypatch.chdir(planted_dir)
    env = {"PATH": str(tmp_path / "bin"), "PATHEXT": ".EXE"}
    assert supervisor.resolve_executable("tool", tmp_path, env) == real
    assert supervisor.resolve_executable("tool", tmp_path, {"PATH": "", "PATHEXT": ".EXE"}) is None


def test_resolve_executable_with_separator_is_relative_to_worker_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    worker_cwd = tmp_path / "w"
    inside = _fake_executable(worker_cwd / "bin", "tool")
    monkeypatch.chdir(tmp_path)
    env = {"PATH": "", "PATHEXT": ".EXE"}
    assert supervisor.resolve_executable("bin/tool", worker_cwd, env) == inside
    assert supervisor.resolve_executable("bin/tool", tmp_path, env) is None


def test_spawn_does_not_run_a_planted_executable_from_the_harness_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_executable(tmp_path, "parity-planted-tool")
    monkeypatch.chdir(tmp_path)
    config = WorkerConfig(id="p", command=("parity-planted-tool",), timeout=2)
    worker = ProcessWorker(config, base_dir=FIXTURES)
    try:
        with pytest.raises(ParityError) as exc:
            worker.describe()
    finally:
        worker.close()
    assert exc.value.code == ErrorCode.WORKER
    assert "command not found" in str(exc.value)


class _ExplodingStream:
    def readline(self, _limit: int = -1) -> bytes:
        raise RuntimeError("boom")


def test_stdout_reader_failure_fails_the_request_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = supervisor._read_stdout
    monkeypatch.setattr(
        supervisor,
        "_read_stdout",
        lambda _stream, responses, max_payload=None: original(
            _ExplodingStream(), responses, max_payload  # type: ignore[arg-type]
        ),
    )
    worker = mode_worker(tmp_path, "ok")
    try:
        with pytest.raises(ParityError) as exc:
            worker.describe()
    finally:
        worker.close()
    assert exc.value.code == ErrorCode.PROTOCOL
    assert "stdout reader failed: RuntimeError: boom" in str(exc.value)


def test_max_payload_above_the_cap_is_rejected() -> None:
    config = WorkerConfig(id="p", command=("x",), timeout=1)
    with pytest.raises(ParityError) as exc:
        ProcessWorker(config, max_payload=supervisor.MAX_PAYLOAD_CAP + 1)
    assert exc.value.code == ErrorCode.CONFIG


# -- Worker environment fidelity (ADR 0005, AC-001-10) --------------------------


def worker_encoding_env(worker: ProcessWorker) -> object:
    worker.describe()
    return worker.run(sample_case())


def test_worker_env_is_inherited_plus_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("PYTHONUTF8", "PYTHONIOENCODING"):
        monkeypatch.delenv(name, raising=False)
    worker = mode_worker(tmp_path, "env")
    try:
        assert worker_encoding_env(worker) == {"PYTHONUTF8": None, "PYTHONIOENCODING": None}
    finally:
        worker.close()

    monkeypatch.setenv("PYTHONUTF8", "1")
    monkeypatch.setenv("PYTHONIOENCODING", "utf-8")
    worker = mode_worker(tmp_path, "env")
    try:
        assert worker_encoding_env(worker) == {"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    finally:
        worker.close()

    worker = mode_worker(tmp_path, "env", PYTHONUTF8="0", PYTHONIOENCODING="cp1252")
    try:
        assert worker_encoding_env(worker) == {"PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"}
    finally:
        worker.close()


def test_naive_worker_fails_unicode_when_env_is_not_forced() -> None:
    # The broken environment is declared in the config, never taken from the ambient shell:
    # on a UTF-8 locale an ambient-only control would silently test nothing.
    config = WorkerConfig(
        id="naive",
        command=(sys.executable, str(FIXTURES / "naive_encoding_worker.py")),
        timeout=5,
        env={"PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"},
    )
    worker = ProcessWorker(config, base_dir=FIXTURES)
    try:
        worker.describe()
        try:
            output = worker.run(sample_case())
        except ParityError as exc:
            assert exc.code in {ErrorCode.PROTOCOL, ErrorCode.WORKER}, exc.code
        else:
            assert output != ["ação", "crédito"], (
                "the harness rescued a worker that never set its encoding"
            )
    finally:
        worker.close()


def test_example_worker_still_passes_after_removing_injection() -> None:
    # Same hostile environment that breaks the naive worker: the example worker sets its own
    # stdio encoding and must stay green without the harness injecting anything.
    config = WorkerConfig(
        id="py",
        command=(sys.executable, str(ROOT / "examples" / "tokenizer" / "workers" / "python" / "worker.py")),
        timeout=5,
        env={"PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"},
    )
    worker = ProcessWorker(config, base_dir=ROOT)
    try:
        assert worker_encoding_env(worker) == ["ação", "crédito"]
    finally:
        worker.close()
