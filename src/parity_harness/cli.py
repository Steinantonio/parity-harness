"""Command-line interface. A thin adapter over the core."""

from __future__ import annotations

import argparse
import os
import platform
import shlex
import subprocess
import sys
import urllib.parse
from collections.abc import Sequence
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
from parity_harness.supervisor import (
    MAX_LINE_BYTES,
    MAX_PAYLOAD_CAP,
    ProcessWorker,
    effective_env,
    resolve_executable,
)


def _console_encodings() -> str:
    """The stdout/stderr encodings as found, before `_force_utf8` changes them."""
    return ", ".join(
        f"{name}={getattr(stream, 'encoding', None) or 'unknown'}"
        for name, stream in (("stdout", sys.stdout), ("stderr", sys.stderr))
    )


def _force_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8")
        except Exception:
            pass


_ENCODING_VARS = ("PYTHONUTF8", "PYTHONIOENCODING")


def _inherited_encoding_env() -> str:
    """The encoding variables a worker inherits from this process, as found.

    Informational only (ADR 0005): the worker may set its own stdio encoding and a
    non-UTF-8 locale is a legitimate setup, so doctor never fails on this.
    """
    found = [f"{name}={os.environ[name]}" for name in _ENCODING_VARS if name in os.environ]
    return " ".join(found) if found else "none"


_YES_HELP = "run the worker commands without asking (for CI)"
_MAX_PAYLOAD_HELP = "largest worker response line in bytes (default: 16 MiB, max: 1 GiB)"


def _positive_int(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not an integer: {text!r}") from None
    if value <= 0:
        raise argparse.ArgumentTypeError(f"must be a positive number of bytes: {text!r}")
    if value > MAX_PAYLOAD_CAP:
        raise argparse.ArgumentTypeError(f"must be at most {MAX_PAYLOAD_CAP} bytes (1 GiB): {text!r}")
    return value


def _add_max_payload(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--max-payload", type=_positive_int, default=MAX_LINE_BYTES, help=_MAX_PAYLOAD_HELP
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="parity",
        description="Prove that independent implementations of the same contract agree.",
    )
    parser.add_argument("--version", action="version", version=f"parity-harness {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init = subparsers.add_parser("init", help="scaffold a contract, two workers and three cases")
    init.add_argument("directory", nargs="?", default=".")

    doctor = subparsers.add_parser("doctor", help="check the environment")
    doctor.add_argument("--config", help="also validate this config, its cases and its workers")

    run = subparsers.add_parser("run", help="run cases against every worker")
    run.add_argument("--config", default="parity.yaml")
    run.add_argument("--all", action="store_true", help="run every case and aggregate")
    run.add_argument("--report", action="append", choices=["text", "json", "junit", "sarif"])
    run.add_argument("--output-dir")
    run.add_argument("--yes", action="store_true", help=_YES_HELP)
    _add_max_payload(run)

    gate = subparsers.add_parser("gate", help="check contractVersion before running")
    gate.add_argument("--config", default="parity.yaml")
    gate.add_argument("--yes", action="store_true", help=_YES_HELP)
    _add_max_payload(gate)

    mutant = subparsers.add_parser("mutant", help="prove the suite can fail")
    mutant.add_argument("--config", default="parity.yaml")
    mutant.add_argument("--yes", action="store_true", help=_YES_HELP)
    _add_max_payload(mutant)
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


def _check_workers(config_path: str) -> list[tuple[str, bool, str]]:
    """Validate the config and cases, and resolve each worker without spawning it."""
    try:
        config, case_file = _load(config_path)
    except ParityError as exc:
        return [("config", False, str(exc))]
    checks: list[tuple[str, bool, str]] = [
        ("config", True, str(config.path)),
        ("cases", True, f"{len(case_file.cases)} case(s)"),
    ]
    base = config.path.parent
    for worker in config.workers:
        cwd = base / worker.cwd if worker.cwd else base
        if not cwd.is_dir():
            checks.append((f"worker {worker.id} cwd", False, f"not a directory: {cwd}"))
            continue
        command = worker.command[0]
        found = resolve_executable(command, cwd, effective_env(worker.env))
        if found is None:
            checks.append(
                (f"worker {worker.id} command", False, f"executable not found: {command}")
            )
        else:
            checks.append((f"worker {worker.id} command", True, str(found)))
    return checks


def _doctor(config_path: str | None = None, console_encodings: str | None = None) -> int:
    checks: list[tuple[str, bool, str]] = []
    checks.append(("python", sys.version_info >= (3, 12), platform.python_version()))
    checks.append(("platform", True, platform.platform()))
    try:
        import yaml

        checks.append(("pyyaml", True, getattr(yaml, "__version__", "unknown")))
    except Exception as exc:  # pragma: no cover - only on a broken install
        checks.append(("pyyaml", False, str(exc)))

    if config_path is None and Path("parity.yaml").is_file():
        config_path = "parity.yaml"
    if config_path is not None:
        checks.extend(_check_workers(config_path))

    if console_encodings is not None:
        print(
            f"INFO console encoding: {console_encodings} "
            "(the harness forces UTF-8 for its own output)"
        )
    print(
        f"INFO inherited encoding env: {_inherited_encoding_env()} "
        "(passed to workers unchanged; workers must set their own stdio encoding)"
    )
    for name, ok, detail in checks:
        print(f"{'OK  ' if ok else 'FAIL'} {name}: {detail}")
    return 0 if all(ok for _, ok, _ in checks) else 2


def _load(config_path: str) -> tuple[Config, CaseFile]:
    config = load_config(config_path)
    case_path = config.path.parent / config.cases.file
    case_file = load_cases(case_path, config.cases.default_compare)
    return config, case_file


def _format_command(command: tuple[str, ...]) -> str:
    if sys.platform == "win32":
        return subprocess.list2cmdline(list(command))
    return shlex.join(command)


def _is_interactive() -> bool:
    """A missing stdin/stderr (e.g. a detached process) is non-interactive."""
    streams = (sys.stdin, sys.stderr)
    if any(stream is None for stream in streams):
        return False
    try:
        return all(stream.isatty() for stream in streams)
    except (AttributeError, ValueError):
        return False


def _confirm_workers(config: Config, assume_yes: bool) -> None:
    """Print every worker command to stderr, then require consent (constitution art. 10)."""
    base = config.path.parent
    for worker in config.workers:
        cwd = base / worker.cwd if worker.cwd else base
        executable = resolve_executable(worker.command[0], cwd, effective_env(worker.env))
        print(
            f"worker {worker.id}: {_format_command(worker.command)} "
            f"(cwd: {cwd.resolve()})",
            file=sys.stderr,
        )
        print(f"  executable: {executable if executable else 'NOT FOUND'}", file=sys.stderr)
        for key in sorted(worker.env):
            print(f"  env {key}={worker.env[key]}", file=sys.stderr)
    if assume_yes:
        return
    if not _is_interactive():
        raise ParityError(
            ErrorCode.CONFIG,
            "refusing to run worker commands without confirmation",
            hint="review the commands above and pass --yes (CI) or run in an interactive terminal",
        )
    print(
        f"Run these {len(config.workers)} worker command(s)? [y/N] ",
        end="",
        file=sys.stderr,
        flush=True,
    )
    try:
        answer = input()
    except EOFError:
        answer = ""
    if answer.strip().lower() not in {"y", "yes"}:
        raise ParityError(ErrorCode.CONFIG, "worker commands not approved")


def _make_workers(config: Config, max_payload: int | None = None) -> list[ProcessWorker]:
    return [
        ProcessWorker(worker, base_dir=config.path.parent, max_payload=max_payload)
        for worker in config.workers
    ]


def _close(workers: list[ProcessWorker]) -> None:
    for worker in workers:
        worker.close()


def _render_report(report: Report, fmt: str, artifact_uri: str | None = None) -> str:
    if fmt == "text":
        return report.render_text()
    if fmt == "json":
        return report.to_json()
    if fmt == "junit":
        return report.to_junit()
    if fmt == "sarif":
        return report.to_sarif(artifact_uri)
    raise ParityError(ErrorCode.CONFIG, f"unknown report format: {fmt}")


_EXTENSIONS = {"text": "txt", "json": "json", "junit": "junit.xml", "sarif": "sarif"}


def _emit_report(
    report: Report,
    formats: Sequence[str],
    output_dir: str | Path | None,
    artifact_uri: str | None = None,
) -> None:
    ordered = list(dict.fromkeys(formats))
    if output_dir is None:
        if len(ordered) != 1:
            raise ParityError(
                ErrorCode.CONFIG,
                "multiple report formats require --output-dir",
                hint="pass --output-dir <dir>",
            )
        print(_render_report(report, ordered[0], artifact_uri))
        return

    directory = Path(output_dir)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        for fmt in ordered:
            path = directory / f"report.{_EXTENSIONS[fmt]}"
            path.write_text(
                _render_report(report, fmt, artifact_uri) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            print(f"wrote {path}")
    except OSError as exc:
        raise ParityError(ErrorCode.CONFIG, f"cannot write report: {exc}") from exc


def _report_plan(
    config: Config, reports: list[str] | None, output_dir: str | None
) -> tuple[list[str], str | Path | None]:
    """The effective formats and output directory. Config applies only without both flags."""
    if reports is not None:
        formats = list(reports)
    else:
        formats = list(config.report.formats)
    directory: str | Path | None = output_dir
    if reports is None and output_dir is None and config.report.output is not None:
        directory = config.path.parent / config.report.output
    if directory is None and len(dict.fromkeys(formats)) != 1:
        raise ParityError(
            ErrorCode.CONFIG,
            "multiple report formats require --output-dir",
            hint="pass --output-dir <dir>",
        )
    return formats, directory


def _artifact_uri(path: Path) -> str:
    """The cases file as a SARIF uri: relative to the cwd (percent-encoded), else `file:`."""
    resolved = path.resolve()
    try:
        relative = resolved.relative_to(Path.cwd().resolve()).as_posix()
        return urllib.parse.quote(relative, safe="/")
    except ValueError:
        return resolved.as_uri()


def _run(
    config_path: str,
    run_all: bool,
    reports: list[str] | None,
    output_dir: str | None,
    assume_yes: bool,
    max_payload: int = MAX_LINE_BYTES,
) -> int:
    try:
        config, case_file = _load(config_path)
        formats, directory = _report_plan(config, reports, output_dir)
        _confirm_workers(config, assume_yes)
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code

    workers = _make_workers(config, max_payload)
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
        _emit_report(
            report,
            formats,
            directory,
            _artifact_uri(config.path.parent / config.cases.file),
        )
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code
    return report.exit_code


def _gate(config_path: str, assume_yes: bool, max_payload: int = MAX_LINE_BYTES) -> int:
    try:
        config, case_file = _load(config_path)
        _confirm_workers(config, assume_yes)
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code

    workers = _make_workers(config, max_payload)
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
    assume_yes: bool,
    max_payload: int = MAX_LINE_BYTES,
) -> int:
    try:
        config, case_file = _load(config_path)
        _confirm_workers(config, assume_yes)
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code

    workers = _make_workers(config, max_payload)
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
    encodings = _console_encodings()
    _force_utf8()
    args = _build_parser().parse_args(argv)
    try:
        return _dispatch(args, encodings)
    except KeyboardInterrupt:
        return 130
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code
    except Exception as exc:  # noqa: BLE001 - last-resort catch-all
        print(f"{ErrorCode.INTERNAL}: {type(exc).__name__}: {exc}", file=sys.stderr)
        print("hint: this is a harness bug; please report it", file=sys.stderr)
        return 4


def _dispatch(args: argparse.Namespace, console_encodings: str | None = None) -> int:
    if args.command == "doctor":
        return _doctor(args.config, console_encodings)
    if args.command == "run":
        return _run(
            args.config, args.all, args.report, args.output_dir, args.yes, args.max_payload
        )
    if args.command == "gate":
        return _gate(args.config, args.yes, args.max_payload)
    if args.command == "init":
        return _init(args.directory)
    if args.command == "mutant":
        return _mutant(
            args.config, args.case, args.mutation, args.worker, args.yes, args.max_payload
        )
    if args.command == "selftest":
        return _selftest()
    if args.command == "explain":
        return _explain(args.config, args.case_id)
    return _not_implemented(str(args.command))
