"""Run the full check N times and require the example report to stay byte-identical.

Each iteration runs the pytest suite, `parity selftest` and the example `parity run`.
Any failure stops the run (no retry). By default the script lowers its own priority so
the repeated work does not load the machine; children inherit it.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAIL_LINES = 40


def lower_priority() -> None:
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        kernel32.SetPriorityClass(ctypes.c_void_p(kernel32.GetCurrentProcess()), 0x4000)
    else:
        os.nice(10)


def child_env() -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    interpreter_dir = str(Path(sys.executable).parent)
    env["PATH"] = interpreter_dir + os.pathsep + env.get("PATH", "")
    return env


def run_command(command: list[str], env: dict[str, str]) -> tuple[int, str, str]:
    completed = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return completed.returncode, completed.stdout, completed.stderr


def tail(text: str) -> str:
    return "\n".join(text.splitlines()[-TAIL_LINES:])


def fail(iteration: int, total: int, command: list[str], stdout: str, stderr: str, why: str) -> int:
    print(f"stability: FAILED at iteration {iteration}/{total}: {why}")
    print(f"command: {' '.join(command)}")
    print(f"--- last {TAIL_LINES} lines ---")
    print(tail(stdout + ("\n" if stdout and stderr else "") + stderr))
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=100)
    parser.add_argument("--pytest-args", default="", help="extra pytest arguments (one string)")
    parser.add_argument("--no-low-priority", action="store_true", help="keep normal priority")
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("--iterations must be at least 1")

    if not args.no_low_priority:
        lower_priority()
    env = child_env()
    python = sys.executable
    extra = args.pytest_args.split()
    pytest = [python, "-m", "pytest", "-p", "no:cacheprovider", "-q", "-o", "addopts=", *extra]
    selftest = [python, "-m", "parity_harness", "selftest"]
    example = [
        python, "-m", "parity_harness", "run",
        "--config", "examples/tokenizer/parity.yaml", "--yes", "--report", "json",
    ]  # fmt: skip

    baseline: str | None = None
    total = args.iterations
    for iteration in range(1, total + 1):
        started = time.perf_counter()
        for command in (pytest, selftest, example):
            code, stdout, stderr = run_command(command, env)
            if code != 0:
                return fail(iteration, total, command, stdout, stderr, f"exit code {code}")
        if baseline is None:
            baseline = stdout
        elif stdout != baseline:
            return fail(
                iteration, total, example, stdout, stderr, "JSON report differs from iteration 1"
            )
        print(f"iteration {iteration}/{total} ok in {time.perf_counter() - started:.1f}s", flush=True)

    print(f"stability: {total}/{total} iterations green, report identical")
    return 0


if __name__ == "__main__":
    sys.exit(main())
