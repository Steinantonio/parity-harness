"""Report model and text/JSON renderers."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from parity_harness.compare import Difference


@dataclass
class Comparison:
    case_id: str
    worker_id: str
    status: str  # matched | diverged | error | skipped | waived
    difference: Difference | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "caseId": self.case_id,
            "workerId": self.worker_id,
            "status": self.status,
        }
        if self.difference is not None:
            payload["field"] = self.difference.field
            payload["expected"] = self.difference.expected
            payload["actual"] = self.difference.actual
        if self.error is not None:
            payload["error"] = self.error
        return payload


@dataclass
class Report:
    contract: str
    contract_version: int
    comparisons: list[Comparison] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors and all(
            comparison.status in {"matched", "skipped", "waived"}
            for comparison in self.comparisons
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract": self.contract,
            "contractVersion": self.contract_version,
            "ok": self.ok,
            "comparisons": [comparison.to_dict() for comparison in self.comparisons],
            "errors": list(self.errors),
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, sort_keys=True, ensure_ascii=False)

    def render_text(self) -> str:
        lines = [f"contract: {self.contract} v{self.contract_version}"]
        for comparison in self.comparisons:
            if comparison.status == "matched":
                lines.append(f" OK  {comparison.case_id} [{comparison.worker_id}]")
            elif comparison.status == "diverged":
                difference = comparison.difference
                lines.append(
                    f" FAIL {comparison.case_id} [{comparison.worker_id}] "
                    f"{difference.field}: expected={difference.expected!r} actual={difference.actual!r}"
                )
            else:
                suffix = f" {comparison.error}" if comparison.error else ""
                lines.append(
                    f" {comparison.status.upper()} {comparison.case_id} "
                    f"[{comparison.worker_id}]{suffix}"
                )
        for error in self.errors:
            lines.append(f" ERROR {error}")
        lines.append("OK" if self.ok else "FAILED")
        return "\n".join(lines)
