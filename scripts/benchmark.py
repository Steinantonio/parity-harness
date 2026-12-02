"""Benchmark the harness: 100 generated cases x 3 workers, run in-process via the library API.

Inputs are built from known lowercase tokens joined by separators, so every expectation is
known by construction under examples/tokenizer/contract.md (not captured from a worker).
"""

from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "tokenizer"
CASE_COUNT = 100
STARTUP_TARGET_S = 2.0
RUN_TARGET_S = 10.0
MEMORY_TARGET_MB = 200.0

WORDS = [
    "rotate", "the", "api", "key", "sev1", "sev2", "escalation", "ação", "crédito", "straße",
    "naïve", "café", "x", "42", "über", "данные", "日本語", "ı", "alpha9", "z",
]  # fmt: skip
SEPARATORS = [" ", "-", "!!! ", ", ", "\t", "\n", " --- ", "_", "😀", " . "]


def lower_priority() -> None:
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        kernel32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x4000)
    else:
        os.nice(10)


def peak_memory_mb() -> float | None:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        psapi = ctypes.windll.psapi
        psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD]
        handle = kernel32.GetCurrentProcess()
        if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            return None
        return counters.PeakWorkingSetSize / (1024 * 1024)
    try:
        import resource
    except ImportError:
        return None
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024


def build_case(index: int, rng: random.Random) -> dict[str, object]:
    tokens = [rng.choice(WORDS) for _ in range(rng.randint(0, 12))]
    parts: list[str] = []
    if rng.random() < 0.3:
        parts.append(rng.choice(SEPARATORS))
    for position, token in enumerate(tokens):
        if position:
            parts.append(rng.choice(SEPARATORS))
        # Upper-case only words whose lowercase mapping returns the same word.
        shown = token.upper() if token.upper().lower() == token and rng.random() < 0.5 else token
        parts.append(shown)
    if rng.random() < 0.3:
        parts.append(rng.choice(SEPARATORS))
    return {
        "id": f"bench-{index:03d}",
        "op": "tokenize",
        "input": "".join(parts),
        "expected": tokens,
        "compare": "exact",
    }


def build_project(directory: Path) -> Path:
    rng = random.Random(1)
    cases = [build_case(index, rng) for index in range(CASE_COUNT)]
    (directory / "cases.json").write_text(
        json.dumps({"schemaVersion": 1, "contractVersion": 1, "cases": cases}, ensure_ascii=False),
        encoding="utf-8",
        newline="\n",
    )
    shutil.copy(EXAMPLE / "contract.md", directory / "contract.md")
    shutil.copytree(EXAMPLE / "workers", directory / "workers")
    config = "\n".join(
        [
            "schemaVersion: 1",
            "contract:",
            "  name: tokenizer",
            "  version: 1",
            "  source: contract.md",
            "workers:",
            "  - id: py",
            "    command: [python, workers/python/worker.py]",
            "    timeout: 30s",
            "  - id: node",
            "    command: [node, workers/node/worker.mjs]",
            "    timeout: 30s",
            "  - id: py2",
            "    command: [python, workers/python/worker.py]",
            "    timeout: 30s",
            "cases:",
            "  file: cases.json",
            "  defaultCompare: exact",
            "report:",
            "  formats: [text]",
            "",
        ]
    )
    path = directory / "parity.yaml"
    path.write_text(config, encoding="utf-8", newline="\n")
    return path


def measure() -> dict[str, object]:
    from parity_harness.api import run
    from parity_harness.cases import load_cases
    from parity_harness.config import load_config
    from parity_harness.supervisor import ProcessWorker

    with tempfile.TemporaryDirectory(prefix="parity-bench-") as tmp:
        config_path = build_project(Path(tmp))
        started = time.perf_counter()
        config = load_config(config_path)
        case_file = load_cases(config.path.parent / config.cases.file, config.cases.default_compare)
        workers = [ProcessWorker(w, base_dir=config.path.parent) for w in config.workers]
        try:
            for worker in workers[:2]:
                worker.describe()
            startup = time.perf_counter() - started

            started = time.perf_counter()
            report = run(config, case_file, workers, fail_fast=False)
            run_seconds = time.perf_counter() - started
        finally:
            for worker in workers:
                worker.close()
    return {
        "startup_s": startup,
        "run_s": run_seconds,
        "cases": len(case_file.cases),
        "workers": len(workers),
        "comparisons": len(report.comparisons),
        "green": bool(report.ok),
        "peak_memory_mb": peak_memory_mb(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print the numbers as JSON")
    parser.add_argument("--no-low-priority", action="store_true", help="keep normal priority")
    args = parser.parse_args()

    if not args.no_low_priority:
        lower_priority()
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    os.environ["PATH"] = str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", "")

    result = measure()
    memory = result["peak_memory_mb"]
    met = {
        "startup": result["startup_s"] < STARTUP_TARGET_S,  # type: ignore[operator]
        "run": result["run_s"] < RUN_TARGET_S,  # type: ignore[operator]
        "memory": memory is None or memory < MEMORY_TARGET_MB,  # type: ignore[operator]
        "green": bool(result["green"]) and result["comparisons"] == CASE_COUNT * 3,
    }
    result["targets_met"] = met
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"startup: {result['startup_s']:.2f}s (target < {STARTUP_TARGET_S:g}s)")
        print(
            f"run: {result['cases']} cases x {result['workers']} workers = "
            f"{result['comparisons']} comparisons in {result['run_s']:.2f}s "
            f"(target < {RUN_TARGET_S:g}s)"
        )
        if memory is None:
            print("peak memory: unavailable on this platform")
        else:
            print(f"peak memory: {memory:.0f} MB (target < {MEMORY_TARGET_MB:g} MB)")
        if not met["green"]:
            print("run was not green")
    return 0 if all(met.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
