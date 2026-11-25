"""Worker protocol and process supervisor.

The worker is a process that speaks NDJSON over stdin/stdout. The supervisor is
the only component that touches the OS: it spawns, enforces request/response
order, applies a timeout and kills the process tree.
"""

from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from parity_harness.cases import Case
from parity_harness.config import WorkerConfig
from parity_harness.errors import ErrorCode, ParityError

_EOF = object()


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


class ProcessWorker:
    """Spawn a worker and speak NDJSON over stdio."""

    def __init__(self, config: WorkerConfig, base_dir: Path | None = None) -> None:
        self.config = config
        self.id = config.id
        self._base_dir = base_dir or Path.cwd()
        self._process: subprocess.Popen[str] | None = None
        self._responses: queue.Queue[Any] = queue.Queue()
        self._stderr_tail: deque[str] = deque(maxlen=20)
        self._next_id = 0

    def _start(self) -> None:
        if self._process is not None:
            return

        cwd = self._base_dir / self.config.cwd if self.config.cwd else self._base_dir
        env = dict(os.environ)
        env.update(self.config.env)
        env.setdefault("PYTHONIOENCODING", "utf-8")
        env.setdefault("PYTHONUTF8", "1")

        creationflags = 0
        if os.name == "nt":
            creationflags = subprocess.CREATE_NEW_PROCESS_GROUP

        try:
            self._process = subprocess.Popen(
                list(self.config.command),
                cwd=str(cwd),
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                bufsize=1,
                creationflags=creationflags,
            )
        except FileNotFoundError as exc:
            raise ParityError(
                ErrorCode.WORKER,
                f"worker {self.id} command not found: {self.config.command[0]}",
                hint="check the command in parity.yaml",
            ) from exc

        threading.Thread(target=self._read_stdout, daemon=True).start()
        threading.Thread(target=self._read_stderr, daemon=True).start()

    def _read_stdout(self) -> None:
        assert self._process is not None and self._process.stdout is not None
        for line in self._process.stdout:
            self._responses.put(line)
        self._responses.put(_EOF)

    def _read_stderr(self) -> None:
        assert self._process is not None and self._process.stderr is not None
        for line in self._process.stderr:
            self._stderr_tail.append(line.rstrip("\n"))

    def _stderr_hint(self) -> str | None:
        if not self._stderr_tail:
            return None
        return "stderr: " + " / ".join(self._stderr_tail)

    def _request(self, payload: dict[str, Any]) -> dict[str, Any]:
        self._start()
        assert self._process is not None and self._process.stdin is not None
        request_id = str(payload["id"])

        try:
            self._process.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            self._process.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            raise ParityError(
                ErrorCode.WORKER,
                f"worker {self.id} closed stdin",
                hint=self._stderr_hint(),
            ) from exc

        try:
            line = self._responses.get(timeout=self.config.timeout)
        except queue.Empty as exc:
            self._kill()
            raise ParityError(
                ErrorCode.WORKER,
                f"worker {self.id} timed out after {self.config.timeout:g}s",
                hint=self._stderr_hint(),
            ) from exc

        if line is _EOF:
            code = self._process.poll()
            raise ParityError(
                ErrorCode.WORKER,
                f"worker {self.id} exited before responding (code {code})",
                hint=self._stderr_hint(),
            )

        try:
            response = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ParityError(
                ErrorCode.PROTOCOL,
                f"worker {self.id} wrote invalid JSON: {line.strip()!r}",
                hint=self._stderr_hint(),
            ) from exc

        if not isinstance(response, dict):
            raise ParityError(
                ErrorCode.PROTOCOL,
                f"worker {self.id} response is not an object",
                hint=self._stderr_hint(),
            )
        if str(response.get("id")) != request_id:
            raise ParityError(
                ErrorCode.PROTOCOL,
                f"worker {self.id} response id {response.get('id')!r} != {request_id!r}",
                hint=self._stderr_hint(),
            )
        return response

    def describe(self) -> WorkerDescription:
        self._next_id += 1
        response = self._request({"id": str(self._next_id), "op": "describe"})
        if not response.get("ok"):
            error = response.get("error") or {}
            raise ParityError(
                ErrorCode.WORKER,
                f"worker {self.id} describe failed: {error.get('message', 'unknown')}",
                hint=self._stderr_hint(),
            )
        result = response.get("result") or {}
        try:
            return WorkerDescription(
                name=str(result["name"]),
                contract_version=int(result["contractVersion"]),
                capabilities=tuple(result.get("capabilities", [])),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ParityError(
                ErrorCode.PROTOCOL,
                f"worker {self.id} describe result is invalid: {result!r}",
            ) from exc

    def run(self, case: Case) -> Any:
        self._next_id += 1
        response = self._request(
            {
                "id": str(self._next_id),
                "op": "run",
                "case": {"id": case.id, "op": case.op, "input": case.input},
            }
        )
        if not response.get("ok"):
            error = response.get("error") or {}
            raise ParityError(
                ErrorCode.WORKER,
                f"worker {self.id} case {case.id} failed: {error.get('message', 'unknown')}",
                case_id=case.id,
                worker_id=self.id,
            )
        if "output" not in response:
            raise ParityError(
                ErrorCode.PROTOCOL,
                f"worker {self.id} case {case.id} returned no output",
                case_id=case.id,
                worker_id=self.id,
            )
        return response["output"]

    def _kill(self) -> None:
        if self._process is None or self._process.poll() is not None:
            return
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(self._process.pid)],
                capture_output=True,
                check=False,
            )
        else:
            self._process.kill()
        try:
            self._process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass

    def close(self) -> None:
        if self._process is None:
            return
        self._kill()
        for stream in (self._process.stdin, self._process.stdout, self._process.stderr):
            if stream is not None:
                try:
                    stream.close()
                except Exception:
                    pass
        self._process = None
