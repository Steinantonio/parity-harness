"""Command-line interface. A thin adapter over the core."""

from __future__ import annotations

import argparse
import platform
import sys

from parity_harness import __version__
from parity_harness.api import run as run_parity
from parity_harness.cases import CaseFile, load_cases
from parity_harness.config import Config, load_config
from parity_harness.errors import ParityError
from parity_harness.gate import check_contract_versions
from parity_harness.supervisor import ProcessWorker


def _force_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8")
        except Exception:
            pass


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="parity",
        description="Prove that independent implementations of the same contract agree.",
    )
    parser.add_argument("--version", action="version", version=f"parity-harness {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init = subparsers.add_parser("init", help="scaffold a contract, two workers and three cases")
    init.add_argument("directory", nargs="?", default=".")

    subparsers.add_parser("doctor", help="check the environment")

    run = subparsers.add_parser("run", help="run cases against every worker")
    run.add_argument("--config", default="parity.yaml")
    run.add_argument("--all", action="store_true", help="run every case and aggregate")
    run.add_argument("--report", action="append", choices=["text", "json", "junit", "sarif"])
    run.add_argument("--output-dir")

    gate = subparsers.add_parser("gate", help="check contractVersion before running")
    gate.add_argument("--config", default="parity.yaml")

    mutant = subparsers.add_parser("mutant", help="prove the suite can fail")
    mutant.add_argument("--case")
    mutant.add_argument("--mutation")

    subparsers.add_parser("selftest", help="run known fixtures")

    explain = subparsers.add_parser("explain", help="show a case and its comparator")
    explain.add_argument("case_id")
    explain.add_argument("--config", default="parity.yaml")

    return parser


def _doctor() -> int:
    checks: list[tuple[str, bool, str]] = []
    checks.append(("python", sys.version_info >= (3, 12), platform.python_version()))
    checks.append(("platform", True, platform.platform()))
    encoding = (sys.stdout.encoding or "").lower()
    checks.append(
        ("stdout-utf8", "utf-8" in encoding or "utf8" in encoding, sys.stdout.encoding or "unknown")
    )
    try:
        import yaml

        checks.append(("pyyaml", True, getattr(yaml, "__version__", "unknown")))
    except Exception as exc:  # pragma: no cover - only on a broken install
        checks.append(("pyyaml", False, str(exc)))

    for name, ok, detail in checks:
        print(f"{'OK  ' if ok else 'FAIL'} {name}: {detail}")
    return 0 if all(ok for _, ok, _ in checks) else 2


def _load(config_path: str) -> tuple[Config, CaseFile]:
    config = load_config(config_path)
    case_path = config.path.parent / config.cases.file
    case_file = load_cases(case_path, config.cases.default_compare)
    return config, case_file


def _make_workers(config: Config) -> list[ProcessWorker]:
    return [ProcessWorker(worker, base_dir=config.path.parent) for worker in config.workers]


def _close(workers: list[ProcessWorker]) -> None:
    for worker in workers:
        worker.close()


def _run(config_path: str, run_all: bool) -> int:
    try:
        config, case_file = _load(config_path)
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code

    workers = _make_workers(config)
    try:
        report = run_parity(config, case_file.cases, workers, fail_fast=not run_all)
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code
    except Exception as exc:
        print(f"E_INTERNAL: {exc}", file=sys.stderr)
        return 4
    finally:
        _close(workers)

    print(report.render_text())
    return report.exit_code


def _gate(config_path: str) -> int:
    try:
        config, _ = _load(config_path)
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code

    workers = _make_workers(config)
    try:
        descriptions = {worker.id: worker.describe() for worker in workers}
        check_contract_versions(config, descriptions)
        print(f"gate: OK ({len(workers)} workers)")
        return 0
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code
    finally:
        _close(workers)


def _not_implemented(command: str) -> int:
    print(f"{command}: not implemented in this skeleton (Wave 1)", file=sys.stderr)
    return 4


def main(argv: list[str] | None = None) -> int:
    _force_utf8()
    args = _build_parser().parse_args(argv)

    if args.command == "doctor":
        return _doctor()
    if args.command == "run":
        return _run(args.config, args.all)
    if args.command == "gate":
        return _gate(args.config)
    if args.command == "init":
        return _not_implemented("init")
    if args.command == "mutant":
        return _not_implemented("mutant")
    if args.command == "selftest":
        return _not_implemented("selftest")
    if args.command == "explain":
        return _not_implemented("explain")
    return _not_implemented(str(args.command))
