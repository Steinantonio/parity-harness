"""The version gate: fail before running a single case."""

from __future__ import annotations

from collections.abc import Mapping

from parity_harness.config import Config
from parity_harness.errors import ErrorCode, ParityError
from parity_harness.supervisor import WorkerDescription


def check_contract_versions(
    config: Config, descriptions: Mapping[str, WorkerDescription]
) -> None:
    expected = config.contract.version
    mismatched = {
        worker_id: description.contract_version
        for worker_id, description in descriptions.items()
        if description.contract_version != expected
    }
    if mismatched:
        raise ParityError(
            ErrorCode.VERSION,
            f"contractVersion mismatch: config={expected} workers={mismatched}",
            hint="bump the contract and every worker together",
        )
