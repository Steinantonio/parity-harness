from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from parity_harness.cases import Case, CaseFile
from parity_harness.errors import ParityError
from parity_harness.supervisor import WorkerDescription


class FakeWorker:
    """In-process worker for core tests. Never touches the OS."""

    def __init__(
        self,
        worker_id: str = "fake",
        version: int = 1,
        outputs: dict[str, Any] | None = None,
        error: ParityError | None = None,
    ) -> None:
        self.id = worker_id
        self.version = version
        self.outputs = outputs or {}
        self.error = error
        self.calls: list[str] = []

    def describe(self) -> WorkerDescription:
        return WorkerDescription(self.id, self.version, ("tokenize",))

    def run(self, case: Case) -> Any:
        self.calls.append(case.id)
        if self.error is not None:
            raise self.error
        output = self.outputs.get(case.id, case.expected)
        if isinstance(output, ParityError):  # e.g. a WorkerErrorReply for this case id
            raise output
        return output

    def close(self) -> None:
        pass


def case_file(cases: Sequence[Case], contract_version: int = 1) -> CaseFile:
    return CaseFile(
        schema_version=1,
        contract_version=contract_version,
        cases=tuple(cases),
    )
