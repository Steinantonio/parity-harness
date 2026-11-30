"""Load and validate `parity.yaml` with strict, fail-closed rules."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

import yaml

from parity_harness.errors import ErrorCode, ParityError
from parity_harness.fingerprint import contract_fingerprint

_ALLOWED_TOP = {"schemaVersion", "contract", "workers", "cases", "report", "gate"}
_ALLOWED_CONTRACT = {"name", "version", "source"}
_ALLOWED_WORKER = {"id", "command", "cwd", "env", "timeout"}
_ALLOWED_CASES = {"file", "defaultCompare"}
_ALLOWED_REPORT = {"formats", "output"}
_ALLOWED_GATE = {"failOn"}
_COMPARATORS = {"ids", "exact", "json-subset", "tolerance"}
_REPORT_FORMATS = {"text", "json", "junit", "sarif"}
_TIMEOUT_RE = re.compile(r"^(?P<value>\d+(?:\.\d+)?)(?P<unit>ms|s|m)$")


def _fail(message: str, hint: str | None = None) -> None:
    raise ParityError(ErrorCode.CONFIG, message, hint=hint)


def _expect_mapping(value: Any, where: str) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        _fail(f"{where} must be a mapping", f"got {type(value).__name__}")
    return value


def _reject_unknown(mapping: Mapping[str, Any], allowed: set[str], where: str) -> None:
    unknown = sorted(set(mapping) - allowed)
    if unknown:
        _fail(f"unknown key(s) in {where}: {', '.join(unknown)}", "remove or rename them")


def _require(mapping: Mapping[str, Any], key: str, where: str) -> Any:
    if key not in mapping:
        _fail(f"missing key in {where}: {key}")
    return mapping[key]


def _parse_timeout(value: Any, where: str) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        _fail(f"{where}.timeout must be a string like 30s or 500ms")
    match = _TIMEOUT_RE.match(value.strip())
    if not match:
        _fail(f"{where}.timeout must match 500ms, 30s or 5m", f"got {value!r}")
    number = float(match.group("value"))
    unit = match.group("unit")
    if unit == "ms":
        return number / 1000
    if unit == "m":
        return number * 60
    return number


@dataclass(frozen=True)
class ContractConfig:
    name: str
    version: int
    source: str


@dataclass(frozen=True)
class WorkerConfig:
    id: str
    command: tuple[str, ...]
    cwd: str | None = None
    env: Mapping[str, str] = field(default_factory=dict)
    timeout: float = 30.0


@dataclass(frozen=True)
class CasesConfig:
    file: str
    default_compare: str | None = None


@dataclass(frozen=True)
class ReportConfig:
    formats: tuple[str, ...] = ("text",)
    output: str | None = None


@dataclass(frozen=True)
class GateConfig:
    fail_on: tuple[str, ...] = ("version-mismatch", "worker-error", "divergence")


@dataclass(frozen=True)
class Config:
    schema_version: int
    contract: ContractConfig
    workers: tuple[WorkerConfig, ...]
    cases: CasesConfig
    report: ReportConfig
    gate: GateConfig
    path: Path
    contract_hash: str | None = None


def load_config(path: str | Path) -> Config:
    config_path = Path(path)
    if not config_path.is_file():
        _fail(f"config not found: {config_path}")

    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        _fail(f"invalid YAML in {config_path}: {exc}")

    root = _expect_mapping(raw, "config")
    _reject_unknown(root, _ALLOWED_TOP, "config")

    schema_version = _require(root, "schemaVersion", "config")
    if schema_version != 1:
        _fail("unsupported schemaVersion", f"expected 1, got {schema_version!r}")

    contract_raw = _expect_mapping(_require(root, "contract", "config"), "contract")
    _reject_unknown(contract_raw, _ALLOWED_CONTRACT, "contract")
    contract = ContractConfig(
        name=str(_require(contract_raw, "name", "contract")),
        version=int(_require(contract_raw, "version", "contract")),
        source=str(_require(contract_raw, "source", "contract")),
    )

    workers_raw = _require(root, "workers", "config")
    if not isinstance(workers_raw, list) or not workers_raw:
        _fail("workers must be a non-empty list")
    workers: list[WorkerConfig] = []
    seen: set[str] = set()
    for index, item in enumerate(workers_raw):
        where = f"workers[{index}]"
        worker_raw = _expect_mapping(item, where)
        _reject_unknown(worker_raw, _ALLOWED_WORKER, where)
        worker_id = str(_require(worker_raw, "id", where))
        if not re.fullmatch(r"[a-z][a-z0-9-]*", worker_id):
            _fail(f"{where}.id must match ^[a-z][a-z0-9-]*$", f"got {worker_id!r}")
        if worker_id in seen:
            _fail(f"duplicate worker id: {worker_id}")
        seen.add(worker_id)
        command_raw = _require(worker_raw, "command", where)
        if (
            not isinstance(command_raw, list)
            or not command_raw
            or not all(isinstance(part, str) for part in command_raw)
        ):
            _fail(f"{where}.command must be a non-empty argv list of strings")
        env_raw = worker_raw.get("env", {})
        if not isinstance(env_raw, dict) or not all(
            isinstance(key, str) and isinstance(value, str) for key, value in env_raw.items()
        ):
            _fail(f"{where}.env must be a mapping of strings to strings")
        workers.append(
            WorkerConfig(
                id=worker_id,
                command=tuple(command_raw),
                cwd=str(worker_raw["cwd"]) if "cwd" in worker_raw else None,
                env=dict(env_raw),
                timeout=_parse_timeout(worker_raw.get("timeout", "30s"), where),
            )
        )

    cases_raw = _expect_mapping(_require(root, "cases", "config"), "cases")
    _reject_unknown(cases_raw, _ALLOWED_CASES, "cases")
    default_compare = cases_raw.get("defaultCompare")
    if default_compare is not None and default_compare not in _COMPARATORS:
        _fail("cases.defaultCompare is unknown", f"expected one of {sorted(_COMPARATORS)}")
    cases = CasesConfig(
        file=str(_require(cases_raw, "file", "cases")),
        default_compare=default_compare,
    )

    report_raw = _expect_mapping(root.get("report", {}), "report")
    _reject_unknown(report_raw, _ALLOWED_REPORT, "report")
    formats = report_raw.get("formats", ["text"])
    if not isinstance(formats, list) or not formats:
        _fail("report.formats must be a non-empty list")
    unknown_formats = sorted(set(formats) - _REPORT_FORMATS)
    if unknown_formats:
        _fail(
            f"unknown report format(s): {', '.join(unknown_formats)}",
            f"expected one of {sorted(_REPORT_FORMATS)}",
        )
    report = ReportConfig(formats=tuple(formats), output=report_raw.get("output"))

    gate_raw = _expect_mapping(root.get("gate", {}), "gate")
    _reject_unknown(gate_raw, _ALLOWED_GATE, "gate")
    fail_on = gate_raw.get("failOn", ["version-mismatch", "worker-error", "divergence"])
    if not isinstance(fail_on, list) or not all(isinstance(item, str) for item in fail_on):
        _fail("gate.failOn must be a list of strings")
    gate = GateConfig(fail_on=tuple(fail_on))

    contract_path = Path(contract.source)
    if not contract_path.is_absolute():
        contract_path = config_path.parent / contract_path
    if not contract_path.is_file():
        _fail(f"contract source not found: {contract_path}")
    contract_hash = contract_fingerprint(contract_path)

    return Config(
        schema_version=1,
        contract=contract,
        workers=tuple(workers),
        cases=cases,
        report=report,
        gate=gate,
        path=config_path,
        contract_hash=contract_hash,
    )
