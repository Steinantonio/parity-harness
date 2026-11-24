"""Worker protocol and process supervisor.

Wave 1 implements the supervisor. This skeleton fixes the interface so the CLI,
the gate and the comparators can be written against it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from parity_harness.cases import Case
from parity_harness.config import WorkerConfig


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

    def __init__(self, config: WorkerConfig) -> None:
        self.config = config
        self.id = config.id

    def describe(self) -> WorkerDescription:
        raise NotImplementedError("Wave 1: spawn the worker and send describe")

    def run(self, case: Case) -> Any:
        raise NotImplementedError("Wave 1: send run and read one response")

    def close(self) -> None:
        raise NotImplementedError("Wave 1: terminate the process tree")
