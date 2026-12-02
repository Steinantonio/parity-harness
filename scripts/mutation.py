"""Measure the mutation score of the comparator core with cosmic-ray.

Creates a fresh session under `.mutation/`, runs every mutant sequentially (one worker,
local distributor), and prints the score. Killed and timed-out mutants count as killed,
incompetent mutants are excluded and reported; any outcome that is not explicitly known is
reported and fails the run. The module under test is backed up first and verified afterwards. Exits 1 below `--threshold`. By default
the script lowers its own priority so the run does not load the machine; children inherit it.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SESSION_DIR = ROOT / ".mutation"
SESSION = SESSION_DIR / "session.sqlite"
CONFIG = ROOT / "cosmic-ray.toml"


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


def module_path() -> Path:
    return ROOT / tomllib.loads(CONFIG.read_text(encoding="utf-8"))["cosmic-ray"]["module-path"]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bitor_is_annotation_only() -> tuple[bool, str]:
    """Check that every `|` in the module sits inside a type annotation.

    Rule: with `from __future__ import annotations` annotations are never evaluated, so
    mutating a `|` inside one cannot change behaviour (an equivalent mutant). The exclusion
    is allowed only if the module has that import and no `|` outside annotations.
    """
    tree = ast.parse(module_path().read_text(encoding="utf-8"))
    deferred = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "__future__"
        and any(alias.name == "annotations" for alias in node.names)
        for node in tree.body
    )
    if not deferred:
        return False, "module lacks `from __future__ import annotations`"
    annotations: list[ast.AST] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            annotations.extend(a.annotation for a in ast.walk(node.args) if isinstance(a, ast.arg) and a.annotation)
            if node.returns:
                annotations.append(node.returns)
        elif isinstance(node, ast.AnnAssign):
            annotations.append(node.annotation)
    inside = {id(n) for root in annotations for n in ast.walk(root)}
    for node in ast.walk(tree):
        is_bitor = isinstance(node, (ast.BinOp, ast.AugAssign)) and isinstance(node.op, ast.BitOr)
        if is_bitor and id(node) not in inside:
            return False, f"`|` in runtime code at line {node.lineno}"
    return True, ""


def runtime_config(exclude_bitor: bool) -> Path:
    """Write the config with this interpreter in the test command.

    On Windows a bare `python` is not resolved through the venv, so a worker would run the
    base interpreter without pytest.
    """
    text = CONFIG.read_text(encoding="utf-8")
    interpreter = Path(sys.executable).as_posix()
    if 'test-command = "python ' not in text:
        raise SystemExit("cosmic-ray.toml: test-command must start with `python `")
    text = text.replace('test-command = "python ', f'test-command = "{interpreter} ', 1)
    if exclude_bitor:
        text += (
            "\n[cosmic-ray.filters.operators-filter]\n"
            'exclude-operators = ["core/ReplaceBinaryOperator_BitOr_.*"]\n'
        )
    path = SESSION_DIR / "cosmic-ray.toml"
    path.write_bytes(text.encode("utf-8"))
    return path


def cosmic_ray(
    args: list[str],
    env: dict[str, str],
    capture: bool = False,
    module: str = "cosmic_ray.cli",
) -> str:
    command = [sys.executable, "-m", module, *args]
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE if capture else None,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(f"cosmic-ray {args[0]} failed with exit code {result.returncode}")
    return result.stdout or ""


def load_results(env: dict[str, str]) -> list[tuple[dict, dict | None]]:
    dump = cosmic_ray(["dump", str(SESSION)], env, capture=True)
    return [tuple(json.loads(line)) for line in dump.splitlines() if line.strip()]


def mutation_site(job: dict) -> tuple[str, int]:
    mutation = job["mutations"][0]
    return mutation["operator_name"], mutation["start_pos"][0]


def classify(results: list[tuple[dict, dict | None]]) -> dict[str, list]:
    groups: dict[str, list] = {
        "killed": [],
        "survived": [],
        "incompetent": [],
        "skipped": [],
        "pending": [],
        "unknown": [],
    }
    for job, result in results:
        if result is None:
            groups["pending"].append((job, result))
        elif result["worker_outcome"] == "skipped":
            groups["skipped"].append((job, result))
        elif result["test_outcome"] == "survived":
            groups["survived"].append((job, result))
        elif result["test_outcome"] == "incompetent":
            groups["incompetent"].append((job, result))
        elif result["test_outcome"] == "killed":
            # A timeout is reported by cosmic-ray as a killed mutant.
            groups["killed"].append((job, result))
        else:
            groups["unknown"].append((job, result))
    return groups


def short_diff(result: dict, limit: int = 6) -> str:
    lines = [
        line
        for line in (result.get("diff") or "").splitlines()
        if line[:1] in "+-" and not line.startswith(("+++", "---"))
    ]
    return "\n".join("      " + line for line in lines[:limit])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--threshold", type=float, default=80.0)
    parser.add_argument("--no-low-priority", action="store_true")
    args = parser.parse_args(argv)

    if not args.no_low_priority:
        lower_priority()
    env = child_env()

    SESSION_DIR.mkdir(exist_ok=True)
    SESSION.unlink(missing_ok=True)
    module = module_path()
    backup = SESSION_DIR / f"{module.name}.orig"
    if backup.exists() and sha256(backup) != sha256(module):
        shutil.copyfile(backup, module)
        print(f"warning: {module.name} differed from {backup.name} (interrupted run); restored it")
    shutil.copyfile(module, backup)
    original_hash = sha256(module)

    started = time.monotonic()
    try:
        exclude_bitor, reason = bitor_is_annotation_only()
        if not exclude_bitor:
            print(f"annotation-only BitOr exclusion disabled: {reason}")
        config = runtime_config(exclude_bitor)
        cosmic_ray(["init", str(config), str(SESSION)], env)
        if exclude_bitor:
            cosmic_ray(
                [str(SESSION), str(config)],
                env,
                module="cosmic_ray.tools.filters.operators_filter",
            )
        # Aborts the run (SystemExit) when the unmutated test command fails.
        cosmic_ray(["baseline", str(config)], env)
        cosmic_ray(["exec", str(config), str(SESSION)], env)
    finally:
        tampered = sha256(module) != original_hash
        if tampered:
            shutil.copyfile(backup, module)
            print(f"error: {module.name} was left modified after the run; restored it from {backup.name}")
    if tampered:
        return 2
    backup.unlink()
    elapsed = time.monotonic() - started

    groups = classify(load_results(env))
    killed, survived = len(groups["killed"]), len(groups["survived"])
    incompetent, pending = len(groups["incompetent"]), len(groups["pending"])
    unknown = len(groups["unknown"])
    excluded = len(groups["skipped"])
    # Raw: every mutant except incompetent ones, excluded ones counted as not killed (an
    # earlier unfiltered run showed all of them survive). Gated: excluded ones removed too.
    raw_total = killed + survived + excluded
    total = killed + survived
    score = 100.0 * killed / total if total else 0.0
    raw_score = 100.0 * killed / raw_total if raw_total else 0.0

    for job, result in sorted(groups["survived"], key=lambda item: mutation_site(item[0])[::-1]):
        operator, line = mutation_site(job)
        print(f"survived: {operator} at line {line}")
        print(short_diff(result))
    print(
        f"mutants: {total}, killed: {killed}, survived: {survived}, "
        f"incompetent: {incompetent}, score: {score:.1f}% (wall time {elapsed:.0f}s)"
    )
    print(
        "raw score: killed / (mutants - incompetent) = "
        f"{killed}/{raw_total} = {raw_score:.1f}%"
    )
    print(
        "gated score: killed / (mutants - excluded annotation-only - incompetent) = "
        f"{killed}/{total} = {score:.1f}% (excluded: {excluded} annotation-only BitOr mutants)"
    )
    for job, result in groups["unknown"]:
        operator, line = mutation_site(job)
        print(
            f"unknown outcome: {operator} at line {line}: "
            f"{result['worker_outcome']}/{result['test_outcome']}"
        )
    if unknown:
        print(f"error: {unknown} mutants have an unknown outcome")
        return 1
    if pending:
        print(f"error: {pending} mutants have no result")
        return 1
    if total == 0 or score < args.threshold:
        print(f"FAIL: score below threshold {args.threshold:.1f}%")
        return 1
    print(f"OK: score meets threshold {args.threshold:.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
