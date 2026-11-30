"""Apply a controlled mutation and require the suite to fail.

A green suite proves nothing until we know it can go red. `parity mutant`
wraps a real worker, perturbs its output in a declared and deterministic way,
and re-runs the cases against the same expectations.

Three outcomes:

- the mutation changed an output and at least one case diverged: exit 0;
- the mutation changed an output and the suite still passed: exit 1,
  "harness did not detect the mutation";
- the mutation never changed an output (a no-op) or the run errored: exit 2,
  because the check proved nothing.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from parity_harness.api import run as run_suite
from parity_harness.cases import Case
from parity_harness.config import Config
from parity_harness.errors import ErrorCode, ParityError
from parity_harness.supervisor import Worker, WorkerDescription


def _fold_accents(value: Any) -> Any:
    """Simulate an ASCII-only lowercase that loses diacritics."""
    if isinstance(value, str):
        decomposed = unicodedata.normalize("NFD", value)
        return "".join(char for char in decomposed if not unicodedata.combining(char))
    if isinstance(value, list):
        return [_fold_accents(item) for item in value]
    if isinstance(value, dict):
        return {key: _fold_accents(item) for key, item in value.items()}
    return value


def _drop_last(value: Any) -> Any:
    if isinstance(value, list) and value:
        return value[:-1]
    return value


def _sort(value: Any) -> Any:
    if isinstance(value, list) and len(value) > 1:
        try:
            return sorted(value)
        except TypeError:
            return value
    return value


def _duplicate_last(value: Any) -> Any:
    if isinstance(value, list) and value:
        return [*value, value[-1]]
    return value


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _bump_number(value: Any) -> Any:
    """Shift every numeric leaf by one, to prove tolerance still detects drift."""
    if _is_number(value):
        return value + 1
    if isinstance(value, list):
        return [_bump_number(item) for item in value]
    if isinstance(value, dict):
        return {key: _bump_number(item) for key, item in value.items()}
    return value


MUTATIONS: dict[str, Callable[[Any], Any]] = {
    "lower-vs-invariant": _fold_accents,
    "drop-last": _drop_last,
    "sort": _sort,
    "duplicate-last": _duplicate_last,
    "bump-number": _bump_number,
}

DEFAULT_MUTATION = "lower-vs-invariant"


@dataclass
class MutantWorker:
    """A worker whose output is passed through a declared mutation."""

    inner: Worker
    mutation: Callable[[Any], Any]
    changed: bool = field(default=False)

    @property
    def id(self) -> str:
        return self.inner.id

    def describe(self) -> WorkerDescription:
        return self.inner.describe()

    def run(self, case: Case) -> Any:
        original = self.inner.run(case)
        mutated = self.mutation(original)
        if mutated != original:
            self.changed = True
        return mutated

    def close(self) -> None:
        self.inner.close()


@dataclass(frozen=True)
class MutantResult:
    worker_id: str
    changed: bool
    detected: bool
    divergences: int
    error: str | None = None

    @property
    def exit_code(self) -> int:
        if self.error is not None or not self.changed:
            return 2
        return 0 if self.detected else 1


def check_mutant(
    config: Config,
    cases: Sequence[Case],
    workers: Sequence[Worker],
    *,
    mutation: str = DEFAULT_MUTATION,
    worker_id: str | None = None,
    case_id: str | None = None,
) -> list[MutantResult]:
    """Mutate one worker at a time and require the suite to notice."""
    if mutation not in MUTATIONS:
        raise ParityError(
            ErrorCode.CONFIG,
            f"unknown mutation: {mutation}",
            hint=f"expected one of {sorted(MUTATIONS)}",
        )

    selected_cases = list(cases)
    if case_id is not None:
        selected_cases = [case for case in cases if case.id == case_id]
        if not selected_cases:
            raise ParityError(
                ErrorCode.CONFIG,
                f"unknown case: {case_id}",
                hint="check the id in the cases file",
            )

    selected_workers = list(workers)
    if worker_id is not None:
        selected_workers = [worker for worker in workers if worker.id == worker_id]
        if not selected_workers:
            raise ParityError(
                ErrorCode.CONFIG,
                f"unknown worker: {worker_id}",
                hint="check the id in parity.yaml",
            )

    mutation_fn = MUTATIONS[mutation]
    results: list[MutantResult] = []

    for worker in selected_workers:
        mutant = MutantWorker(inner=worker, mutation=mutation_fn)
        report = run_suite(config, selected_cases, [mutant], fail_fast=False)

        if report.error_code:
            results.append(
                MutantResult(
                    worker_id=worker.id,
                    changed=mutant.changed,
                    detected=False,
                    divergences=0,
                    error="; ".join(report.errors) or report.error_code,
                )
            )
            continue

        divergences = sum(
            1 for comparison in report.comparisons if comparison.status == "diverged"
        )
        if divergences == 0:
            errors = [
                comparison.error
                for comparison in report.comparisons
                if comparison.status == "error" and comparison.error
            ]
            if errors:
                results.append(
                    MutantResult(
                        worker_id=worker.id,
                        changed=mutant.changed,
                        detected=False,
                        divergences=0,
                        error=f"worker error during mutation run: {errors[0]}",
                    )
                )
                continue

        results.append(
            MutantResult(
                worker_id=worker.id,
                changed=mutant.changed,
                detected=divergences > 0,
                divergences=divergences,
            )
        )

    return results
