"""Command-line interface. A thin adapter over the core."""

from __future__ import annotations

import argparse
import platform
import sys
from pathlib import Path

from parity_harness import __version__
from parity_harness.api import run as run_parity
from parity_harness.cases import CaseFile, load_cases
from parity_harness.config import Config, load_config
from parity_harness.errors import ErrorCode, ParityError
from parity_harness.explain import find_case, render_case
from parity_harness.gate import check_contract_versions
from parity_harness.mutant import DEFAULT_MUTATION, MUTATIONS, check_mutant
from parity_harness.report import Report
from parity_harness.scaffold import init_project
from parity_harness.selftest import run_selftest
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
    mutant.add_argument("--config", default="parity.yaml")
    mutant.add_argument("--case")
    mutant.add_argument("--worker")
    mutant.add_argument(
        "--mutation",
        choices=sorted(MUTATIONS),
        default=DEFAULT_MUTATION,
    )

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


def _render_report(report: Report, fmt: str) -> str:
    if fmt == "text":
        return report.render_text()
    if fmt == "json":
        return report.to_json()
    if fmt == "junit":
        return report.to_junit()
    if fmt == "sarif":
        return report.to_sarif()
    raise ParityError(ErrorCode.CONFIG, f"unknown report format: {fmt}")


_EXTENSIONS = {"text": "txt", "json": "json", "junit": "junit.xml", "sarif": "sarif"}


def _emit_report(report: Report, formats: list[str], output_dir: str | None) -> None:
    ordered = list(dict.fromkeys(formats))
    if output_dir is None:
        if len(ordered) != 1:
            raise ParityError(
                ErrorCode.CONFIG,
                "multiple report formats require --output-dir",
                hint="pass --output-dir <dir>",
            )
        print(_render_report(report, ordered[0]))
        return

    directory = Path(output_dir)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        for fmt in ordered:
            path = directory / f"report.{_EXTENSIONS[fmt]}"
            path.write_text(
                _render_report(report, fmt) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            print(f"wrote {path}")
    except OSError as exc:
        raise ParityError(ErrorCode.CONFIG, f"cannot write report: {exc}") from exc


def _run(
    config_path: str,
    run_all: bool,
    reports: list[str] | None,
    output_dir: str | None,
) -> int:
    try:
        config, case_file = _load(config_path)
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code

    workers = _make_workers(config)
    try:
        report = run_parity(config, case_file, workers, fail_fast=not run_all)
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code
    except Exception as exc:
        print(f"E_INTERNAL: {exc}", file=sys.stderr)
        return 4
    finally:
        _close(workers)

    try:
        _emit_report(report, reports or ["text"], output_dir)
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code
    return report.exit_code


def _gate(config_path: str) -> int:
    try:
        config, case_file = _load(config_path)
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code

    workers = _make_workers(config)
    try:
        descriptions = {worker.id: worker.describe() for worker in workers}
        check_contract_versions(config, descriptions, case_file.contract_version)
        print(f"gate: OK ({len(workers)} workers)")
        return 0
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code
    finally:
        _close(workers)


def _mutant(
    config_path: str,
    case_id: str | None,
    mutation: str,
    worker_id: str | None,
) -> int:
    try:
        config, case_file = _load(config_path)
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code

    workers = _make_workers(config)
    try:
        results = check_mutant(
            config,
            case_file,
            workers,
            mutation=mutation,
            worker_id=worker_id,
            case_id=case_id,
        )
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code
    except Exception as exc:
        print(f"E_INTERNAL: {exc}", file=sys.stderr)
        return 4
    finally:
        _close(workers)

    exit_code = 0
    print(f"mutant: {mutation}")
    for result in results:
        if result.error is not None:
            print(f" FAIL {result.worker_id}: {result.error}")
            exit_code = max(exit_code, result.exit_code)
        elif not result.changed:
            print(
                f" FAIL {result.worker_id}: mutation had no effect; "
                "choose another mutation or case"
            )
            exit_code = max(exit_code, 2)
        elif result.detected:
            print(
                f" OK   {result.worker_id}: detected "
                f"({result.divergences} divergence(s))"
            )
        else:
            print(f" FAIL {result.worker_id}: harness did not detect the mutation")
            exit_code = max(exit_code, 1)
    print("mutant: OK" if exit_code == 0 else "mutant: FAILED")
    return exit_code


def _selftest() -> int:
    report = run_selftest()
    print(report.render_text())
    return report.exit_code


def _init(directory: str) -> int:
    try:
        result = init_project(Path(directory))
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code

    print(f"created {len(result.files)} file(s) in {result.directory}")
    for path in result.files:
        print(f"  {path.relative_to(result.directory)}")
    print("next: run `parity run --config parity.yaml` inside that directory")
    return 0


def _explain(config_path: str, case_id: str) -> int:
    try:
        _, case_file = _load(config_path)
        case = find_case(case_file.cases, case_id)
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code

    print(render_case(case))
    return 0


def _not_implemented(command: str) -> int:
    print(f"{command}: not implemented in this skeleton (Wave 1)", file=sys.stderr)
    return 4


def main(argv: list[str] | None = None) -> int:
    _force_utf8()
    args = _build_parser().parse_args(argv)
    try:
        return _dispatch(args)
    except KeyboardInterrupt:
        return 130
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code
    except Exception as exc:  # noqa: BLE001 - last-resort catch-all
        print(f"{ErrorCode.INTERNAL}: {type(exc).__name__}: {exc}", file=sys.stderr)
        print("hint: this is a harness bug; please report it", file=sys.stderr)
        return 4


def _dispatch(args: argparse.Namespace) -> int:
    if args.command == "doctor":
        return _doctor()
    if args.command == "run":
        return _run(args.config, args.all, args.report, args.output_dir)
    if args.command == "gate":
        return _gate(args.config)
    if args.command == "init":
        return _init(args.directory)
    if args.command == "mutant":
        return _mutant(args.config, args.case, args.mutation, args.worker)
    if args.command == "selftest":
        return _selftest()
    if args.command == "explain":
        return _explain(args.config, args.case_id)
    return _not_implemented(str(args.command))
