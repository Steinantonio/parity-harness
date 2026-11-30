"""The version gate: fail before running a single case."""

from __future__ import annotations

from collections.abc import Mapping

from parity_harness.config import Config
from parity_harness.errors import ErrorCode, ParityError
from parity_harness.supervisor import WorkerDescription


def check_contract_versions(
    config: Config,
    descriptions: Mapping[str, WorkerDescription],
    cases_version: int | None = None,
) -> None:
    expected = config.contract.version
    mismatched = {
        worker_id: description.contract_version
        for worker_id, description in descriptions.items()
        if description.contract_version != expected
    }
    cases_mismatch = cases_version is not None and cases_version != expected
    if mismatched or cases_mismatch:
        cases_part = f" cases={cases_version}" if cases_version is not None else ""
        raise ParityError(
            ErrorCode.VERSION,
            f"contractVersion mismatch: config={expected}{cases_part} "
            f"workers={mismatched}",
            hint="bump the contract and every worker together",
        )
