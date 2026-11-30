"""Load and validate `parity.yaml` with strict, fail-closed rules."""

from __future__ import annotations

import math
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
# Upper bound for a worker timeout (24 hours): larger values overflow the queue wait
# and are never a sensible per-request limit.
MAX_TIMEOUT_SECONDS = 24 * 60 * 60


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


def _expect_str(value: Any, where: str) -> str:
    if not isinstance(value, str):
        _fail(f"{where} must be a string", f"got {type(value).__name__}")
    return value


def _expect_int(value: Any, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(f"{where} must be an integer", f"got {value!r}")
    return value


def _expect_str_list(value: Any, where: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        _fail(f"{where} must be a list of strings")
    return value


def _parse_timeout(value: Any, where: str) -> float:
    if isinstance(value, bool):
        _fail(f"{where}.timeout must be a positive number or a string like 30s")
    if isinstance(value, (int, float)):
        if not math.isfinite(value) or value <= 0:
            _fail(f"{where}.timeout must be a positive finite number", f"got {value!r}")
        return _cap_timeout(float(value), where, value)
    if not isinstance(value, str):
        _fail(f"{where}.timeout must be a string like 30s or 500ms")
    match = _TIMEOUT_RE.match(value.strip())
    if not match:
        _fail(f"{where}.timeout must match 500ms, 30s or 5m", f"got {value!r}")
    number = float(match.group("value"))
    unit = match.group("unit")
    seconds = number / 1000 if unit == "ms" else number * 60 if unit == "m" else number
    if not math.isfinite(seconds) or seconds <= 0:
        _fail(f"{where}.timeout must be positive", f"got {value!r}")
    return _cap_timeout(seconds, where, value)


def _cap_timeout(seconds: float, where: str, original: Any) -> float:
    if seconds > MAX_TIMEOUT_SECONDS:
        _fail(f"{where}.timeout must be at most 24h", f"got {original!r}")
    return seconds


def _has_nul(text: str) -> bool:
    return "\x00" in text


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
    except UnicodeDecodeError as exc:
        _fail(f"config is not valid UTF-8: {config_path}: {exc}")
    except OSError as exc:
        _fail(f"cannot read config {config_path}: {exc}")
    except RecursionError:
        _fail(f"config is nested too deeply: {config_path}")

    root = _expect_mapping(raw, "config")
    _reject_unknown(root, _ALLOWED_TOP, "config")

    schema_version = _require(root, "schemaVersion", "config")
    if schema_version != 1:
        _fail("unsupported schemaVersion", f"expected 1, got {schema_version!r}")

    contract_raw = _expect_mapping(_require(root, "contract", "config"), "contract")
    _reject_unknown(contract_raw, _ALLOWED_CONTRACT, "contract")
    contract = ContractConfig(
        name=_expect_str(_require(contract_raw, "name", "contract"), "contract.name"),
        version=_expect_int(
            _require(contract_raw, "version", "contract"), "contract.version"
        ),
        source=_expect_str(
            _require(contract_raw, "source", "contract"), "contract.source"
        ),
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
        worker_id = _expect_str(_require(worker_raw, "id", where), f"{where}.id")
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
        if any(_has_nul(part) for part in command_raw):
            _fail(f"{where}.command must not contain NUL characters")
        env_raw = worker_raw.get("env", {})
        if not isinstance(env_raw, dict) or not all(
            isinstance(key, str) and isinstance(value, str) for key, value in env_raw.items()
        ):
            _fail(f"{where}.env must be a mapping of strings to strings")
        for key, value in env_raw.items():
            if not key or "=" in key or _has_nul(key):
                _fail(f"{where}.env has an invalid variable name: {key!r}", "names must be non-empty without = or NUL")
            if _has_nul(value):
                _fail(f"{where}.env.{key} must not contain NUL characters")
        if isinstance(worker_raw.get("cwd"), str) and _has_nul(worker_raw["cwd"]):
            _fail(f"{where}.cwd must not contain NUL characters")
        workers.append(
            WorkerConfig(
                id=worker_id,
                command=tuple(command_raw),
                cwd=_expect_str(worker_raw["cwd"], f"{where}.cwd") if "cwd" in worker_raw else None,
                env=dict(env_raw),
                timeout=_parse_timeout(worker_raw.get("timeout", "30s"), where),
            )
        )

    cases_raw = _expect_mapping(_require(root, "cases", "config"), "cases")
    _reject_unknown(cases_raw, _ALLOWED_CASES, "cases")
    default_compare = cases_raw.get("defaultCompare")
    if default_compare is not None and (
        not isinstance(default_compare, str) or default_compare not in _COMPARATORS
    ):
        _fail("cases.defaultCompare is unknown", f"expected one of {sorted(_COMPARATORS)}")
    cases = CasesConfig(
        file=_expect_str(_require(cases_raw, "file", "cases"), "cases.file"),
        default_compare=default_compare,
    )

    report_raw = _expect_mapping(root.get("report", {}), "report")
    _reject_unknown(report_raw, _ALLOWED_REPORT, "report")
    formats = report_raw.get("formats", ["text"])
    if not isinstance(formats, list) or not formats:
        _fail("report.formats must be a non-empty list")
    _expect_str_list(formats, "report.formats")
    unknown_formats = sorted(set(formats) - _REPORT_FORMATS)
    if unknown_formats:
        _fail(
            f"unknown report format(s): {', '.join(unknown_formats)}",
            f"expected one of {sorted(_REPORT_FORMATS)}",
        )
    output = report_raw.get("output")
    if output is not None:
        _expect_str(output, "report.output")
    report = ReportConfig(formats=tuple(formats), output=output)

    gate_raw = _expect_mapping(root.get("gate", {}), "gate")
    _reject_unknown(gate_raw, _ALLOWED_GATE, "gate")
    fail_on = gate_raw.get("failOn", ["version-mismatch", "worker-error", "divergence"])
    _expect_str_list(fail_on, "gate.failOn")
    gate = GateConfig(fail_on=tuple(fail_on))

    contract_path = Path(contract.source)
    if not contract_path.is_absolute():
        contract_path = config_path.parent / contract_path
    if not contract_path.is_file():
        _fail(f"contract source not found: {contract_path}")
    try:
        contract_hash = contract_fingerprint(contract_path)
    except (OSError, UnicodeDecodeError) as exc:
        _fail(f"cannot read contract source {contract_path}: {exc}")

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
