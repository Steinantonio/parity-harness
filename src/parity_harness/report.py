"""Report model and text, JSON, JUnit and SARIF renderers.

Every renderer is deterministic: no wall-clock timestamp, no hostname, no
random id. The same comparisons always produce byte-identical output.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any

from parity_harness import __version__
from parity_harness.compare import Difference

_SARIF_RULES: tuple[dict[str, Any], ...] = (
    {
        "id": "E_DIVERGENCE",
        "name": "ContractDivergence",
        "shortDescription": {
            "text": "A worker disagrees with the contract expectation."
        },
        "defaultConfiguration": {"level": "error"},
    },
    {
        "id": "E_CONFIG",
        "name": "ConfigurationError",
        "shortDescription": {"text": "The config or cases file is invalid."},
        "defaultConfiguration": {"level": "error"},
    },
    {
        "id": "E_PROTOCOL",
        "name": "ProtocolViolation",
        "shortDescription": {
            "text": "A worker violated the NDJSON request/response protocol."
        },
        "defaultConfiguration": {"level": "error"},
    },
    {
        "id": "E_WORKER",
        "name": "WorkerError",
        "shortDescription": {
            "text": "A worker crashed, timed out or returned an error."
        },
        "defaultConfiguration": {"level": "error"},
    },
    {
        "id": "E_VERSION",
        "name": "VersionMismatch",
        "shortDescription": {
            "text": "A worker declares a different contractVersion."
        },
        "defaultConfiguration": {"level": "error"},
    },
    {
        "id": "E_INTERNAL",
        "name": "InternalError",
        "shortDescription": {"text": "The harness itself failed."},
        "defaultConfiguration": {"level": "error"},
    },
)

# Characters invalid in XML 1.0: C0 controls except \t \n \r, lone surrogates,
# U+FFFE and U+FFFF.
_XML_INVALID_RE = re.compile(
    "[\x00-\x08\x0b\x0c\x0e-\x1f" + "\ud800-\udfff" + "\ufffe\uffff]"
)


def _xml_escape_char(match: re.Match[str]) -> str:
    code = ord(match.group(0))
    return f"\\x{code:02x}" if code < 0x100 else f"\\u{code:04x}"


def _xml_safe(text: str) -> str:
    """Replace XML-invalid characters with a visible `\\xNN` / `\\uNNNN` escape."""
    return _XML_INVALID_RE.sub(_xml_escape_char, text)


@dataclass
class Comparison:
    case_id: str
    worker_id: str
    status: str  # matched | diverged | error | skipped | waived
    difference: Difference | None = None
    error: str | None = None
    error_code: str | None = None
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "caseId": self.case_id,
            "workerId": self.worker_id,
            "status": self.status,
        }
        if self.reason is not None:
            payload["reason"] = self.reason
        if self.difference is not None:
            payload["field"] = self.difference.field
            payload["expected"] = self.difference.expected
            payload["actual"] = self.difference.actual
        if self.error is not None:
            payload["error"] = self.error
        if self.error_code is not None:
            payload["errorCode"] = self.error_code
        return payload

    def describe(self) -> str:
        if self.status == "diverged" and self.difference is not None:
            difference = self.difference
            return (
                f"{difference.field}: expected={difference.expected!r} "
                f"actual={difference.actual!r}"
            )
        if self.status == "error":
            return self.error or "worker error"
        return self.status


@dataclass
class Report:
    contract: str
    contract_version: int
    comparisons: list[Comparison] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    error_code: str | None = None
    contract_source: str | None = None
    contract_hash: str | None = None
    cases_hash: str | None = None
    worker_contract_versions: dict[str, int] = field(default_factory=dict)
    cases_contract_version: int | None = None
    # case id -> 1-based line in the cases file. SARIF only: never in to_dict/JSON.
    case_lines: dict[str, int] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors and all(
            comparison.status in {"matched", "skipped", "waived"}
            for comparison in self.comparisons
        )

    @property
    def exit_code(self) -> int:
        if self.error_code == "E_VERSION":
            return 3
        if self.error_code == "E_INTERNAL":
            return 4
        if self.error_code:
            return 2
        if any(comparison.status == "error" for comparison in self.comparisons):
            return 2
        if any(comparison.status == "diverged" for comparison in self.comparisons):
            return 1
        return 0

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "contract": self.contract,
            "contractVersion": self.contract_version,
            "contractHash": self.contract_hash,
            "casesHash": self.cases_hash,
            "workerContractVersions": dict(self.worker_contract_versions),
            "ok": self.ok,
            "exitCode": self.exit_code,
            "errorCode": self.error_code,
            "comparisons": [comparison.to_dict() for comparison in self.comparisons],
            "errors": list(self.errors),
        }
        if self.cases_contract_version is not None:
            payload["casesContractVersion"] = self.cases_contract_version
        return payload

    def to_json(self) -> str:
        return json.dumps(
            self.to_dict(), indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False
        )

    def render_text(self) -> str:
        lines = [f"contract: {self.contract} v{self.contract_version}"]
        if self.contract_hash is not None:
            lines.append(f"contractHash: {self.contract_hash}")
        if self.cases_hash is not None:
            lines.append(f"casesHash: {self.cases_hash}")
        if self.cases_contract_version is not None:
            lines.append(f"casesContractVersion: v{self.cases_contract_version}")
        if self.worker_contract_versions:
            versions = ", ".join(
                f"{worker_id}=v{version}"
                for worker_id, version in sorted(self.worker_contract_versions.items())
            )
            lines.append(f"workerContractVersions: {versions}")
        for comparison in self.comparisons:
            if comparison.status == "matched":
                lines.append(f" OK  {comparison.case_id} [{comparison.worker_id}]")
            elif comparison.status == "diverged":
                lines.append(
                    f" FAIL {comparison.case_id} [{comparison.worker_id}] "
                    f"{comparison.describe()}"
                )
            else:
                detail = comparison.error or comparison.reason
                suffix = f" {detail}" if detail else ""
                lines.append(
                    f" {comparison.status.upper()} {comparison.case_id} "
                    f"[{comparison.worker_id}]{suffix}"
                )
        for error in self.errors:
            lines.append(f" ERROR {error}")
        lines.append("OK" if self.ok else "FAILED")
        return "\n".join(lines)

    def to_junit(self) -> str:
        failures = sum(
            1 for comparison in self.comparisons if comparison.status == "diverged"
        )
        errors = sum(
            1 for comparison in self.comparisons if comparison.status == "error"
        ) + len(self.errors)
        skipped = sum(
            1
            for comparison in self.comparisons
            if comparison.status in {"skipped", "waived"}
        )
        suite = ET.Element(
            "testsuite",
            {
                "name": _xml_safe(f"parity.{self.contract}"),
                "tests": str(len(self.comparisons) + len(self.errors)),
                "failures": str(failures),
                "errors": str(errors),
                "skipped": str(skipped),
            },
        )
        properties: dict[str, str] = {}
        if self.contract_hash is not None:
            properties["contractHash"] = self.contract_hash
        if self.cases_hash is not None:
            properties["casesHash"] = self.cases_hash
        if self.cases_contract_version is not None:
            properties["casesContractVersion"] = str(self.cases_contract_version)
        properties.update(
            {
                f"workerContractVersion.{worker_id}": str(version)
                for worker_id, version in self.worker_contract_versions.items()
            }
        )
        if properties:
            properties_node = ET.SubElement(suite, "properties")
            for name, value in sorted(properties.items()):
                ET.SubElement(
                    properties_node,
                    "property",
                    {"name": _xml_safe(name), "value": _xml_safe(value)},
                )

        for comparison in self.comparisons:
            testcase = ET.SubElement(
                suite,
                "testcase",
                {
                    "name": _xml_safe(comparison.case_id),
                    "classname": _xml_safe(
                        f"parity.{self.contract}.{comparison.worker_id}"
                    ),
                },
            )
            if comparison.status == "diverged":
                message = _xml_safe(comparison.describe())
                failure = ET.SubElement(testcase, "failure", {"message": message})
                failure.text = message
            elif comparison.status == "error":
                message = _xml_safe(comparison.error or "worker error")
                error = ET.SubElement(testcase, "error", {"message": message})
                error.text = message
            elif comparison.status in {"skipped", "waived"}:
                message = comparison.status
                if comparison.reason:
                    message = f"{comparison.status}: {comparison.reason}"
                ET.SubElement(testcase, "skipped", {"message": _xml_safe(message)})

        for raw_message in self.errors:
            message = _xml_safe(raw_message)
            testcase = ET.SubElement(
                suite,
                "testcase",
                {
                    "name": "version-gate" if self.error_code == "E_VERSION" else "harness",
                    "classname": _xml_safe(f"parity.{self.contract}"),
                },
            )
            error = ET.SubElement(testcase, "error", {"message": message})
            error.text = message

        body = ET.tostring(suite, encoding="unicode")
        return '<?xml version="1.0" encoding="UTF-8"?>\n' + body

    def _locations(
        self, comparison: Comparison, artifact_uri: str | None
    ) -> list[dict[str, Any]]:
        location: dict[str, Any] = {
            "logicalLocations": [{"name": comparison.worker_id, "kind": "module"}]
        }
        if artifact_uri is not None:
            physical: dict[str, Any] = {"artifactLocation": {"uri": artifact_uri}}
            line = self.case_lines.get(comparison.case_id)
            if line is not None:
                physical["region"] = {"startLine": line}
            location["physicalLocation"] = physical
        return [location]

    def to_sarif(self, artifact_uri: str | None = None) -> str:
        results: list[dict[str, Any]] = []

        for comparison in self.comparisons:
            if comparison.status == "diverged":
                results.append(
                    {
                        "ruleId": "E_DIVERGENCE",
                        "level": "error",
                        "message": {
                            "text": (
                                f"{comparison.case_id} [{comparison.worker_id}] "
                                f"{comparison.describe()}"
                            )
                        },
                        "locations": self._locations(comparison, artifact_uri),
                        "properties": {
                            "caseId": comparison.case_id,
                            "workerId": comparison.worker_id,
                            "field": comparison.difference.field
                            if comparison.difference
                            else "value",
                        },
                    }
                )
            elif comparison.status == "error":
                results.append(
                    {
                        "ruleId": comparison.error_code or "E_WORKER",
                        "level": "error",
                        "message": {
                            "text": (
                                f"{comparison.case_id} [{comparison.worker_id}] "
                                f"{comparison.error or 'worker error'}"
                            )
                        },
                        "locations": self._locations(comparison, artifact_uri),
                        "properties": {
                            "caseId": comparison.case_id,
                            "workerId": comparison.worker_id,
                        },
                    }
                )

        if self.error_code:
            results.append(
                {
                    "ruleId": self.error_code,
                    "level": "error",
                    "message": {
                        "text": "; ".join(self.errors) or self.error_code,
                    },
                }
            )

        run: dict[str, Any] = {
            "tool": {
                "driver": {
                    "name": "parity-harness",
                    "version": __version__,
                    "rules": list(_SARIF_RULES),
                }
            },
            "results": results,
        }
        run_properties: dict[str, Any] = {}
        if self.contract_hash is not None:
            run_properties["contractHash"] = self.contract_hash
        if self.cases_hash is not None:
            run_properties["casesHash"] = self.cases_hash
        if self.cases_contract_version is not None:
            run_properties["casesContractVersion"] = self.cases_contract_version
        if self.worker_contract_versions:
            run_properties["workerContractVersions"] = dict(
                self.worker_contract_versions
            )
        if run_properties:
            run["properties"] = run_properties

        payload: dict[str, Any] = {
            "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "version": "2.1.0",
            "runs": [run],
        }
        return json.dumps(
            payload, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False
        )
