"""Public library API.

The CLI is an adapter over this function. The same core must produce the same
report for the same inputs.
"""

from __future__ import annotations

from collections.abc import Sequence

from parity_harness.cases import Case, CaseFile
from parity_harness.compare import Difference, compare
from parity_harness.config import Config
from parity_harness.errors import ErrorCode, ParityError, WorkerErrorReply
from parity_harness.fingerprint import cases_fingerprint
from parity_harness.gate import check_contract_versions
from parity_harness.report import Comparison, Report
from parity_harness.supervisor import Worker


def _error_comparison(case: Case, worker: Worker, exc: ParityError) -> Comparison:
    return Comparison(
        case.id,
        worker.id,
        "error",
        error=str(exc),
        error_code=exc.code.value,
    )


def run(
    config: Config,
    case_file: CaseFile,
    workers: Sequence[Worker],
    *,
    fail_fast: bool = True,
) -> Report:
    if not isinstance(case_file, CaseFile):
        raise TypeError(
            "run() requires a CaseFile (use load_cases); "
            f"got {type(case_file).__name__}"
        )
    cases_version = case_file.contract_version
    cases = case_file.cases

    report = Report(
        contract=config.contract.name,
        contract_version=config.contract.version,
        contract_source=config.contract.source,
        contract_hash=config.contract_hash,
        cases_contract_version=cases_version,
        case_lines={case.id: case.line for case in cases if case.line is not None},
    )

    try:
        report.cases_hash = cases_fingerprint(case_file.contract_version, cases)
        descriptions = {}
        for worker in workers:
            descriptions[worker.id] = worker.describe()
        report.worker_contract_versions = {
            worker_id: description.contract_version
            for worker_id, description in descriptions.items()
        }
        check_contract_versions(config, descriptions, cases_version)
    except ParityError as exc:
        report.error_code = exc.code.value
        report.errors.append(str(exc))
        return report

    for case in cases:
        if case.status == "skipped":
            report.comparisons.append(
                Comparison(case.id, "*", "skipped", reason=case.reason)
            )
            continue
        if case.status == "known-divergence":
            report.comparisons.append(
                Comparison(case.id, "*", "waived", reason=case.reason)
            )
            continue

        case_comparisons: list[Comparison] = []
        for worker in workers:
            try:
                output = worker.run(case)
            except WorkerErrorReply as exc:
                if case.expects_error:
                    output = {"error": {"code": exc.reply_code}}
                else:
                    case_comparisons.append(_error_comparison(case, worker, exc))
                    continue
            except ParityError as exc:
                case_comparisons.append(_error_comparison(case, worker, exc))
                continue
            else:
                if case.expects_error:
                    case_comparisons.append(
                        Comparison(
                            case.id,
                            worker.id,
                            "diverged",
                            difference=Difference(
                                case.id,
                                "error.code (worker returned a result instead of an error)",
                                case.expected,
                                output,
                            ),
                        )
                    )
                    continue

            difference = compare(case, output)
            if difference is None:
                case_comparisons.append(Comparison(case.id, worker.id, "matched"))
            else:
                case_comparisons.append(
                    Comparison(case.id, worker.id, "diverged", difference=difference)
                )

        report.comparisons.extend(case_comparisons)
        if fail_fast and any(
            comparison.status in {"diverged", "error"} for comparison in case_comparisons
        ):
            return report

    if not any(
        comparison.status in {"matched", "diverged", "error"}
        for comparison in report.comparisons
    ):
        report.error_code = ErrorCode.CONFIG.value
        report.errors.append(
            "no case was executed: every selected case is skipped or "
            "known-divergence, so the run proves nothing"
        )

    return report
