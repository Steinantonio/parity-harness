"""Public library API.

The CLI is an adapter over this function. The same core must produce the same
report for the same inputs.
"""

from __future__ import annotations

from collections.abc import Sequence

from parity_harness.cases import Case
from parity_harness.compare import compare
from parity_harness.config import Config
from parity_harness.errors import ParityError
from parity_harness.fingerprint import cases_fingerprint
from parity_harness.gate import check_contract_versions
from parity_harness.report import Comparison, Report
from parity_harness.supervisor import Worker


def run(
    config: Config,
    cases: Sequence[Case],
    workers: Sequence[Worker],
    *,
    fail_fast: bool = True,
) -> Report:
    report = Report(
        contract=config.contract.name,
        contract_version=config.contract.version,
        contract_source=config.contract.source,
        contract_hash=config.contract_hash,
    )

    try:
        report.cases_hash = cases_fingerprint(config.contract.version, cases)
        descriptions = {}
        for worker in workers:
            descriptions[worker.id] = worker.describe()
        report.worker_contract_versions = {
            worker_id: description.contract_version
            for worker_id, description in descriptions.items()
        }
        check_contract_versions(config, descriptions)
    except ParityError as exc:
        report.error_code = exc.code.value
        report.errors.append(str(exc))
        return report

    for case in cases:
        if case.status == "skipped":
            report.comparisons.append(Comparison(case.id, "*", "skipped"))
            continue
        if case.status == "known-divergence":
            report.comparisons.append(Comparison(case.id, "*", "waived"))
            continue

        for worker in workers:
            try:
                output = worker.run(case)
            except ParityError as exc:
                report.comparisons.append(
                    Comparison(
                        case.id,
                        worker.id,
                        "error",
                        error=str(exc),
                        error_code=exc.code.value,
                    )
                )
                if fail_fast:
                    return report
                continue

            difference = compare(case, output)
            if difference is None:
                report.comparisons.append(Comparison(case.id, worker.id, "matched"))
            else:
                report.comparisons.append(
                    Comparison(case.id, worker.id, "diverged", difference=difference)
                )
                if fail_fast:
                    return report

    return report
