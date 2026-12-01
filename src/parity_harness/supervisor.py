"""Worker protocol and process supervisor.

The worker is a process that speaks NDJSON over stdin/stdout. The supervisor is
the only component that touches the OS: it spawns, enforces request/response
order, applies a timeout and kills the whole process tree.

Any fatal failure (timeout, EOF, bad framing, invalid JSON, wrong id, invalid
shape) kills the tree and marks the worker broken. The next request restarts it
(at most MAX_RESTARTS times) and re-checks `describe`.
"""

from __future__ import annotations

import json
import os
import queue
import re
import signal
import subprocess
import threading
import time
from collections import deque
from dataclasses import dataclass
from collections.abc import Mapping
from pathlib import Path
from types import TracebackType
from typing import IO, Any, Protocol

from parity_harness.cases import Case, has_unencodable_text, reject_non_finite_float
from parity_harness.config import WorkerConfig
from parity_harness.errors import ErrorCode, ParityError, WorkerErrorReply

MAX_LINE_BYTES = 16 * 1024 * 1024
MAX_PAYLOAD_CAP = 1024 * 1024 * 1024
MAX_RESTARTS = 3
STDERR_CHUNK_BYTES = 8 * 1024
STDERR_ENTRY_CHARS = 500

_LINE = "line"
_OVERSIZE = "oversize"
_EOF = "eof"
_FATAL = "fatal"

_ANSI = re.compile(
    r"\x1b\[[0-?]*[ -/]*[@-~]"  # CSI
    r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"  # OSC
)


@dataclass(frozen=True)
class WorkerDescription:
    name: str
    contract_version: int
    capabilities: tuple[str, ...]


class Worker(Protocol):
    id: str

    def describe(self) -> WorkerDescription: ...

    def run(self, case: Case) -> Any: ...

    def close(self) -> None: ...


if os.name == "nt":
    import ctypes

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    _kernel32.CreateJobObjectW.restype = ctypes.c_void_p
    _kernel32.SetInformationJobObject.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_void_p,
        ctypes.c_uint32,
    ]
    _kernel32.SetInformationJobObject.restype = ctypes.c_int
    _kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    _kernel32.AssignProcessToJobObject.restype = ctypes.c_int
    _kernel32.TerminateJobObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    _kernel32.TerminateJobObject.restype = ctypes.c_int
    _kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    _kernel32.CloseHandle.restype = ctypes.c_int

    class _BasicLimits(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", ctypes.c_uint32),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", ctypes.c_uint32),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", ctypes.c_uint32),
            ("SchedulingClass", ctypes.c_uint32),
        ]

    class _IoCounters(ctypes.Structure):
        _fields_ = [(name, ctypes.c_uint64) for name in (
            "ReadOperationCount",
            "WriteOperationCount",
            "OtherOperationCount",
            "ReadTransferCount",
            "WriteTransferCount",
            "OtherTransferCount",
        )]

    class _ExtendedLimits(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", _BasicLimits),
            ("IoInfo", _IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
    _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000

    class _Job:
        """Windows Job Object that kills every member when terminated or closed."""

        def __init__(self) -> None:
            handle = _kernel32.CreateJobObjectW(None, None)
            if not handle:
                raise ctypes.WinError(ctypes.get_last_error())
            self._handle: int | None = handle
            limits = _ExtendedLimits()
            limits.BasicLimitInformation.LimitFlags = _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            ok = _kernel32.SetInformationJobObject(
                handle,
                _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                ctypes.byref(limits),
                ctypes.sizeof(limits),
            )
            if not ok:
                error = ctypes.WinError(ctypes.get_last_error())
                self.close()
                raise error

        def assign(self, process_handle: int) -> None:
            if not _kernel32.AssignProcessToJobObject(self._handle, process_handle):
                raise ctypes.WinError(ctypes.get_last_error())

        def terminate(self) -> bool:
            if self._handle is None:
                return False
            return bool(_kernel32.TerminateJobObject(self._handle, 1))

        def close(self) -> None:
            if self._handle is not None:
                _kernel32.CloseHandle(self._handle)
                self._handle = None


def effective_env(overrides: Mapping[str, str]) -> dict[str, str]:
    """The worker environment: the harness environment updated with the worker overrides."""
    env = dict(os.environ)
    if os.name == "nt":  # variable names are case-insensitive there
        lowered = {key.lower() for key in overrides}
        env = {key: value for key, value in env.items() if key.lower() not in lowered}
    env.update(overrides)
    return env


def _candidates(path: Path, env: Mapping[str, str]) -> list[Path]:
    if os.name != "nt":
        return [path]
    pathext = next((v for k, v in env.items() if k.upper() == "PATHEXT"), None)
    extensions = [e for e in (pathext or ".COM;.EXE;.BAT;.CMD").split(";") if e]
    if path.suffix.lower() in {e.lower() for e in extensions}:
        return [path]
    return [path, *(path.with_name(path.name + e) for e in extensions)]


def _is_executable(path: Path) -> bool:
    if not path.is_file():
        return False
    return os.name == "nt" or os.access(path, os.X_OK)


def resolve_executable(command0: str, cwd: Path, env: Mapping[str, str]) -> Path | None:
    """Resolve argv[0] the way the worker will run it, or None when it does not exist.

    A name containing a separator is relative to the worker cwd. A bare name is looked
    up on the worker's effective PATH only: never in the harness cwd, which Windows
    CreateProcess would otherwise search first.
    """
    base = cwd.resolve()
    if "/" in command0 or (os.name == "nt" and "\\" in command0):
        direct = Path(command0)
        direct = direct if direct.is_absolute() else base / direct
        return next((c for c in _candidates(direct, env) if _is_executable(c)), None)
    path_value = next((v for k, v in env.items() if k.upper() == "PATH"), "")
    for entry in path_value.split(os.pathsep):
        if not entry:
            continue
        directory = Path(entry)
        directory = directory if directory.is_absolute() else base / directory
        for candidate in _candidates(directory / command0, env):
            if _is_executable(candidate):
                return candidate
    return None


def _read_stdout(
    stream: IO[bytes],
    responses: queue.Queue[tuple[str, bytes]],
    max_payload: int | None = None,
) -> None:
    limit = MAX_LINE_BYTES if max_payload is None else max_payload
    try:
        while True:
            line = stream.readline(limit + 1)
            if not line:
                break
            if len(line) > limit:
                responses.put((_OVERSIZE, b""))
                return
            responses.put((_LINE, line))
    except (OSError, ValueError):
        pass
    except Exception as exc:  # never die silently: the request must fail by name
        responses.put((_FATAL, f"{type(exc).__name__}: {exc}".encode("utf-8", "replace")))
        return
    responses.put((_EOF, b""))


def _read_stderr(stream: IO[bytes], tail: deque[str], lock: threading.Lock) -> None:
    try:
        while True:
            # Bounded read: a worker that never writes a newline cannot grow memory.
            raw = stream.readline(STDERR_CHUNK_BYTES)
            if not raw:
                break
            text = _ANSI.sub("", raw.decode("utf-8", errors="replace")).rstrip("\r\n")
            with lock:
                tail.append(text[:STDERR_ENTRY_CHARS])
    except (OSError, ValueError):
        pass


def _reject_constant(name: str) -> Any:
    raise ValueError(f"non-finite number {name} is not valid JSON")


class _FatalGuard:
    # A class, not @contextmanager: ParityError is a frozen dataclass, and
    # contextmanager would try to assign __traceback__ on it when re-raising.
    def __init__(self, worker: ProcessWorker) -> None:
        self._worker = worker

    def __enter__(self) -> None:
        return None

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> bool:
        if isinstance(exc, ParityError):
            self._worker._mark_broken(exc)
        return False


class ProcessWorker:
    """Spawn a worker and speak NDJSON over stdio."""

    def __init__(
        self,
        config: WorkerConfig,
        base_dir: Path | None = None,
        max_payload: int | None = None,
    ) -> None:
        if max_payload is not None and not 0 < max_payload <= MAX_PAYLOAD_CAP:
            raise ParityError(
                ErrorCode.CONFIG,
                f"max payload must be between 1 and {MAX_PAYLOAD_CAP} bytes",
            )
        self.config = config
        self._max_payload = max_payload
        self.id = config.id
        self._base_dir = base_dir or Path.cwd()
        self._process: subprocess.Popen[bytes] | None = None
        self._job: Any = None
        self._threads: tuple[threading.Thread, ...] = ()
        self._responses: queue.Queue[tuple[str, bytes]] = queue.Queue()
        self._stderr_tail: deque[str] = deque(maxlen=20)
        self._stderr_lock = threading.Lock()
        self._next_id = 0
        self._broken = False
        self._restarts = 0
        self._first_failure: str | None = None
        self._first_description: WorkerDescription | None = None
        self._last_request_id: str | None = None

    # -- process lifecycle -------------------------------------------------

    def _start(self) -> None:
        if self._process is not None:
            return

        cwd = self._base_dir / self.config.cwd if self.config.cwd else self._base_dir
        if not cwd.is_dir():
            raise ParityError(
                ErrorCode.CONFIG,
                f"worker {self.id} cwd not found: {cwd}",
                hint="check the cwd in parity.yaml",
            )
        env = effective_env(self.config.env)
        executable = resolve_executable(self.config.command[0], cwd, env)
        if executable is None:
            raise ParityError(
                ErrorCode.WORKER,
                f"worker {self.id} command not found: {self.config.command[0]}",
                hint="check the command in parity.yaml",
            )
        env.setdefault("PYTHONIOENCODING", "utf-8")
        env.setdefault("PYTHONUTF8", "1")

        creationflags = 0
        new_session = False
        if os.name == "nt":
            creationflags = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            new_session = True

        try:
            process = subprocess.Popen(
                [str(executable), *self.config.command[1:]],
                cwd=str(cwd),
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=creationflags,
                start_new_session=new_session,
            )
        except FileNotFoundError as exc:
            raise ParityError(
                ErrorCode.WORKER,
                f"worker {self.id} command not found: {self.config.command[0]}",
                hint="check the command in parity.yaml",
            ) from exc
        except (OSError, ValueError) as exc:
            raise ParityError(
                ErrorCode.WORKER,
                f"worker {self.id} could not start: {exc}",
                hint="check the command and cwd in parity.yaml",
            ) from exc

        self._process = process
        self._job = self._attach_job(process)
        self._responses = queue.Queue()
        self._stderr_tail = deque(maxlen=20)
        self._last_request_id = None
        assert process.stdout is not None and process.stderr is not None
        self._threads = (
            threading.Thread(target=_read_stdout, args=(process.stdout, self._responses, self._max_payload), daemon=True),
            threading.Thread(
                target=_read_stderr,
                args=(process.stderr, self._stderr_tail, self._stderr_lock),
                daemon=True,
            ),
        )
        for thread in self._threads:
            thread.start()

    @staticmethod
    def _attach_job(process: subprocess.Popen[bytes]) -> Any:
        """Put the worker in a Job Object (Windows only); None means use the fallback.

        A child spawned in the instant between Popen and the assignment escapes the
        job; the window is tiny and the fallback has the same gap.
        """
        if os.name != "nt":
            return None
        job = None
        try:
            job = _Job()
            job.assign(int(process._handle))  # type: ignore[attr-defined]
            return job
        except OSError:
            # Job creation failed (restricted environment): _kill_tree falls back to
            # `taskkill /F /T`, which cannot reach orphans whose parent already exited.
            if job is not None:
                job.close()
            return None

    @staticmethod
    def _taskkill(pid: int) -> None:
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                capture_output=True,
                check=False,
                timeout=10,
            )
        except subprocess.TimeoutExpired:
            pass

    def _kill_tree(self, process: subprocess.Popen[bytes]) -> None:
        if os.name == "nt":
            terminated = self._job is not None and self._job.terminate()
            if not terminated and process.poll() is None:
                self._taskkill(process.pid)
        elif process.returncode is None:
            # The group id is the leader's pid. Only signal it while the leader is
            # unreaped (returncode is None): a reaped pid can be reused by an unrelated
            # process. Callers that must wait for the exit first use `_await_exit`,
            # which does not reap, so orphans in the group are still reached here.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            process.kill()

    @staticmethod
    def _await_exit(process: subprocess.Popen[bytes], timeout: float) -> None:
        """Wait up to `timeout` for the leader to exit without reaping it on POSIX."""
        if os.name == "nt":
            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                pass
            return
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                done = os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
            except ChildProcessError:
                return
            if done is not None:
                return
            time.sleep(0.01)

    def _teardown(self) -> None:
        """Kill the tree and release handles without blocking on pipes held by orphans."""
        process = self._process
        if process is None:
            return
        threads = self._threads
        self._process = None
        self._threads = ()

        self._kill_tree(process)
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass
        for thread in threads:
            thread.join(timeout=1)

        streams = (process.stdin, process.stdout, process.stderr)
        alive = (False, *(thread.is_alive() for thread in threads))
        for stream, reader_alive in zip(streams, alive):
            # Closing a pipe another thread is blocked reading would block here.
            if stream is None or reader_alive:
                continue
            try:
                stream.close()
            except Exception:
                pass
        if self._job is not None:
            self._job.close()
            self._job = None

    def close(self) -> None:
        self._teardown()

    # -- failure handling --------------------------------------------------

    def _stderr_hint(self) -> str | None:
        with self._stderr_lock:
            tail = list(self._stderr_tail)
        if not tail:
            return None
        return "stderr: " + " / ".join(tail)

    def _mark_broken(self, exc: ParityError) -> None:
        self._broken = True
        if self._first_failure is None:
            self._first_failure = exc.message
        self._teardown()

    def _fatal(self) -> _FatalGuard:
        """Any ParityError raised inside leaves the worker unusable until restarted."""
        return _FatalGuard(self)

    def _restart_if_broken(self) -> bool:
        if not self._broken:
            return False
        if self._restarts >= MAX_RESTARTS:
            raise ParityError(
                ErrorCode.WORKER,
                f"worker {self.id} abandoned after {MAX_RESTARTS} restarts; "
                f"first failure: {self._first_failure}",
            )
        self._restarts += 1
        self._broken = False
        return True

    # -- protocol ----------------------------------------------------------

    def _protocol_error(self, message: str) -> ParityError:
        # Tear down first so the stderr reader has drained: the hint ends up in reports
        # and must not depend on thread timing.
        self._teardown()
        return ParityError(ErrorCode.PROTOCOL, f"worker {self.id} {message}", hint=self._stderr_hint())

    def _timeout_error(self) -> ParityError:
        self._teardown()
        return ParityError(
            ErrorCode.WORKER,
            f"worker {self.id} timed out after {self.config.timeout:g}s",
            hint=self._stderr_hint(),
        )

    def _reject_unsolicited_output(self) -> None:
        """A line left over from before this request must not be taken as its reply."""
        pending: list[tuple[str, bytes]] = []
        while True:
            try:
                pending.append(self._responses.get_nowait())
            except queue.Empty:
                break
        for kind, data in pending:
            if kind == _FATAL:
                raise self._protocol_error(f"stdout reader failed: {data.decode('utf-8', 'replace')}")
        if any(kind != _EOF for kind, _ in pending):
            previous = self._last_request_id
            when = f"after the response to request {previous}" if previous else "before the first request"
            raise self._protocol_error(f"wrote unsolicited output {when}")
        for item in pending:  # keep EOF so a dead worker is reported as such
            self._responses.put(item)

    def _write_request(self, process: subprocess.Popen[bytes], payload: dict[str, Any]) -> None:
        """Write one request line, bounded by the timeout (a worker may never read stdin)."""
        stdin = process.stdin
        assert stdin is not None
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8") + b"\n"
        failures: list[BaseException] = []

        def write() -> None:
            try:
                stdin.write(data)
                stdin.flush()
            except (OSError, ValueError) as exc:  # BrokenPipeError is an OSError
                failures.append(exc)

        writer = threading.Thread(target=write, daemon=True)
        writer.start()
        writer.join(timeout=self.config.timeout)
        if writer.is_alive():
            error = self._timeout_error()  # killing the tree breaks the pipe
            writer.join(timeout=1)
            raise error
        if failures:
            self._teardown()
            raise ParityError(
                ErrorCode.WORKER,
                f"worker {self.id} closed stdin",
                hint=self._stderr_hint(),
            ) from failures[0]

    def _request(self, payload: dict[str, Any]) -> dict[str, Any]:
        self._start()
        process = self._process
        assert process is not None and process.stdin is not None
        request_id = str(payload["id"])

        self._reject_unsolicited_output()
        started = time.monotonic()
        self._write_request(process, payload)

        remaining = max(0.0, self.config.timeout - (time.monotonic() - started))
        try:
            kind, data = self._responses.get(timeout=remaining)
        except queue.Empty as exc:
            raise self._timeout_error() from exc

        if kind == _EOF:
            self._await_exit(process, 1)
            self._teardown()
            code = process.returncode
            raise ParityError(
                ErrorCode.WORKER,
                f"worker {self.id} exited before responding (code {code})",
                hint=self._stderr_hint(),
            )
        if kind == _FATAL:
            raise self._protocol_error(f"stdout reader failed: {data.decode('utf-8', 'replace')}")
        if kind == _OVERSIZE:
            raise self._protocol_error(f"wrote a line longer than {self._max_payload or MAX_LINE_BYTES} bytes")

        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise self._protocol_error(f"wrote invalid UTF-8: {exc}") from exc
        try:
            response = json.loads(
                text, parse_constant=_reject_constant, parse_float=reject_non_finite_float
            )
        except (ValueError, RecursionError) as exc:
            raise self._protocol_error(f"wrote invalid JSON: {text.strip()[:200]!r}") from exc
        if has_unencodable_text(response):
            raise self._protocol_error("wrote a string that is not valid Unicode (lone surrogate)")

        if not isinstance(response, dict):
            raise self._protocol_error("response is not an object")
        response_id = response.get("id")
        if not isinstance(response_id, str) or response_id != request_id:
            raise self._protocol_error(f"response id {response_id!r} != {request_id!r}")
        ok = response.get("ok")
        if not isinstance(ok, bool):
            raise self._protocol_error(f"response ok is not a boolean: {ok!r}")
        if not ok:
            error = response.get("error")
            if not isinstance(error, dict) or not isinstance(error.get("code"), str):
                raise self._protocol_error("ok=false response needs an error object with a string code")
        self._last_request_id = request_id
        return response

    def _describe_once(self) -> WorkerDescription:
        self._next_id += 1
        with self._fatal():
            response = self._request({"id": str(self._next_id), "op": "describe"})
        if not response["ok"]:
            raise ParityError(
                ErrorCode.WORKER,
                f"worker {self.id} describe failed: {response['error'].get('message', 'unknown')}",
                hint=self._stderr_hint(),
            )
        with self._fatal():
            result = response.get("result")
            if not isinstance(result, dict):
                raise self._protocol_error(f"describe result is invalid: {result!r}")
            name = result.get("name")
            version = result.get("contractVersion")
            capabilities = result.get("capabilities")
            if (
                not isinstance(name, str)
                or isinstance(version, bool)
                or not isinstance(version, int)
                or not isinstance(capabilities, list)
                or not all(isinstance(item, str) for item in capabilities)
            ):
                raise self._protocol_error(f"describe result is invalid: {result!r}")
        description = WorkerDescription(name, version, tuple(capabilities))
        if self._first_description is None:
            self._first_description = description
        return description

    def describe(self) -> WorkerDescription:
        self._restart_if_broken()
        return self._describe_once()

    def _redescribe(self) -> None:
        with self._fatal():
            first = self._first_description
            description = self._describe_once()
            if first is not None and description != first:
                changed = [
                    f"{label} {old!r} -> {new!r}"
                    for label, old, new in (
                        ("name", first.name, description.name),
                        ("contractVersion", first.contract_version, description.contract_version),
                        ("capabilities", first.capabilities, description.capabilities),
                    )
                    if old != new
                ]
                raise self._protocol_error(f"description changed after restart: {'; '.join(changed)}")

    def run(self, case: Case) -> Any:
        if self._restart_if_broken():
            self._redescribe()
        self._next_id += 1
        with self._fatal():
            response = self._request(
                {
                    "id": str(self._next_id),
                    "op": "run",
                    "case": {"id": case.id, "op": case.op, "input": case.input},
                }
            )
        if not response["ok"]:
            reply_code = response["error"]["code"]
            reply_message = response["error"].get("message")
            shown = reply_message if isinstance(reply_message, str) else "unknown"
            raise WorkerErrorReply(
                ErrorCode.WORKER,
                f"worker {self.id} case {case.id} failed: {reply_code}: {shown}",
                case_id=case.id,
                worker_id=self.id,
                reply_code=reply_code,
                reply_message=reply_message if isinstance(reply_message, str) else None,
            )
        if "output" not in response:
            error = ParityError(
                ErrorCode.PROTOCOL,
                f"worker {self.id} case {case.id} returned no output",
                case_id=case.id,
                worker_id=self.id,
            )
            self._mark_broken(error)
            raise error
        return response["output"]
