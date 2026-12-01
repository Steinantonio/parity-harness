"""Bootstrap a local demo environment, then exercise the CLI offline.

The wrapper scripts select a Python >=3.12 interpreter. This program creates
or reuses `.venv`, installs the project from the checkout, resolves Node >=22,
and invokes the demo using only local workers. Network is used only if package
dependencies need to be downloaded during the bootstrap.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Sequence

ROOT = Path(__file__).resolve().parents[1]
VENV = ROOT / ".venv"
WHEELHOUSE_ENV = "PARITY_WHEELHOUSE"
MIN_NODE_MAJOR = 22
BOOTSTRAP_MARKER = ".parity-demo-bootstrap.sha256"


class DemoError(Exception):
    """A bootstrap prerequisite or command failed."""


def _format_command(command: Sequence[str]) -> str:
    if os.name == "nt":
        return subprocess.list2cmdline(list(command))
    import shlex

    return shlex.join(command)


def _run(command: Sequence[str], *, env: dict[str, str] | None = None) -> None:
    print(f"+ {_format_command(command)}", flush=True)
    completed = subprocess.run(list(command), cwd=ROOT, env=env, check=False)
    if completed.returncode != 0:
        raise DemoError(
            f"command failed with exit {completed.returncode}: "
            f"{_format_command(command)}"
        )


def _probe(command: Sequence[str]) -> str | None:
    try:
        result = subprocess.run(
            list(command),
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def _venv_python() -> Path:
    if os.name == "nt":
        return VENV / "Scripts" / "python.exe"
    return VENV / "bin" / "python"


def _python_version(executable: Path) -> tuple[int, int] | None:
    result = _probe(
        [
            str(executable),
            "-c",
            "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')",
        ]
    )
    if result is None:
        return None
    try:
        major, minor = result.split(".", maxsplit=1)
        return int(major), int(minor)
    except ValueError:
        return None


def _ensure_venv() -> Path:
    uv = shutil.which("uv")
    python = _venv_python()

    if VENV.exists():
        if not python.is_file():
            raise DemoError(
                f"{VENV} exists but has no Python interpreter; "
                "rename/remove it yourself, then rerun the demo"
            )
        version = _python_version(python)
        if version is None or version < (3, 12):
            raise DemoError(
                f"{VENV} uses an incompatible Python; "
                "rename/remove it yourself, then rerun with Python 3.12+"
            )
        return python

    if uv:
        result = subprocess.run(
            [uv, "venv", str(VENV), "--python", sys.executable],
            cwd=ROOT,
            check=False,
        )
        if result.returncode == 0 and python.is_file():
            return python
        print("uv venv was unavailable; falling back to Python's built-in venv.")
        if VENV.exists():
            shutil.rmtree(VENV)

    result = subprocess.run(
        [sys.executable, "-m", "venv", str(VENV)],
        cwd=ROOT,
        check=False,
    )
    if result.returncode != 0 or not python.is_file():
        if VENV.exists():
            shutil.rmtree(VENV)
        hint = (
            "install Python's venv/ensurepip component, or install uv and retry"
        )
        raise DemoError(f"could not create {VENV}; {hint}")

    return python


def _install_dependencies(python: Path) -> str:
    wheelhouse_value = os.environ.get(WHEELHOUSE_ENV)
    wheelhouse = Path(wheelhouse_value).expanduser() if wheelhouse_value else None
    if wheelhouse is not None and not wheelhouse.is_dir():
        raise DemoError(f"{WHEELHOUSE_ENV} is not a directory: {wheelhouse}")

    uv = shutil.which("uv")
    if uv:
        command = [uv, "pip", "install", "--python", str(python)]
        if wheelhouse is not None:
            command.extend(["--offline", "--find-links", str(wheelhouse)])
        command.extend(["-e", "."])
        print(f"+ {_format_command(command)}", flush=True)
        completed = subprocess.run(command, cwd=ROOT, check=False)
        if completed.returncode == 0:
            return "uv"
        print(
            f"uv installation failed with exit {completed.returncode}; "
            "falling back to Python pip with the same package-index settings.",
            file=sys.stderr,
            flush=True,
        )

    pip_probe = _probe([str(python), "-m", "pip", "--version"])
    if pip_probe is None:
        ensurepip = subprocess.run(
            [str(python), "-m", "ensurepip", "--upgrade"],
            cwd=ROOT,
            check=False,
        )
        if ensurepip.returncode != 0:
            raise DemoError(
                "pip and ensurepip are unavailable. Install Python with pip/venv "
                "or install uv; no dependency source was changed automatically."
            )

    command = [str(python), "-m", "pip", "install"]
    if wheelhouse is not None:
        command.extend(["--no-index", "--find-links", str(wheelhouse)])
    command.extend(["-e", "."])
    _run(command)
    return "pip"


def _dependency_fingerprint() -> str:
    return hashlib.sha256((ROOT / "pyproject.toml").read_bytes()).hexdigest()


def _dependencies_are_ready(python: Path) -> bool:
    marker = VENV / BOOTSTRAP_MARKER
    if not marker.is_file():
        return False
    try:
        recorded = marker.read_text(encoding="ascii").strip()
    except OSError:
        return False
    if recorded != _dependency_fingerprint():
        return False
    return (
        _probe(
            [
                str(python),
                "-c",
                "import yaml, parity_harness; print('ready')",
            ]
        )
        == "ready"
    )


def _record_dependencies_ready() -> None:
    marker = VENV / BOOTSTRAP_MARKER
    marker.write_text(_dependency_fingerprint() + "\n", encoding="ascii")


def _node_candidates() -> list[Path]:
    candidates: list[Path] = []

    explicit = os.environ.get("NODE_EXE")
    if explicit:
        candidates.append(Path(explicit).expanduser())

    path_node = shutil.which("node")
    if path_node:
        candidates.append(Path(path_node))

    home = Path.home()
    if os.name == "nt":
        program_files = os.environ.get("ProgramFiles")
        if program_files:
            candidates.append(Path(program_files) / "nodejs" / "node.exe")
        program_files_x86 = os.environ.get("ProgramFiles(x86)")
        if program_files_x86:
            candidates.append(Path(program_files_x86) / "nodejs" / "node.exe")
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            candidates.append(
                Path(local_app_data) / "Programs" / "nodejs" / "node.exe"
            )
        nvm_symlink = os.environ.get("NVM_SYMLINK")
        if nvm_symlink:
            candidates.append(Path(nvm_symlink) / "node.exe")
        nvm_home = os.environ.get("NVM_HOME")
        if nvm_home:
            candidates.extend(sorted(Path(nvm_home).glob("v*/node.exe"), reverse=True))
    else:
        candidates.extend(
            [
                Path("/usr/local/bin/node"),
                Path("/usr/bin/node"),
                home / ".volta" / "bin" / "node",
            ]
        )
        candidates.extend(
            sorted(
                (home / ".nvm" / "versions" / "node").glob("*/bin/node"),
                reverse=True,
            )
        )
        candidates.extend(
            sorted(
                (home / ".local" / "share" / "fnm" / "node-versions").glob(
                    "*/installation/bin/node"
                ),
                reverse=True,
            )
        )
        fnm_dir = os.environ.get("FNM_DIR")
        if fnm_dir:
            candidates.extend(
                sorted(
                    (Path(fnm_dir) / "node-versions").glob("*/installation/bin/node"),
                    reverse=True,
                )
            )

    unique: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        key = os.path.normcase(str(candidate))
        if key not in seen and candidate.is_file():
            seen.add(key)
            unique.append(candidate)
    return unique


def _find_node() -> tuple[Path, str]:
    examined: list[str] = []
    for candidate in _node_candidates():
        version = _probe([str(candidate), "--version"])
        if version is None:
            continue
        match = re.fullmatch(r"v?(\d+)\.\d+\.\d+", version)
        if match is None:
            examined.append(f"{candidate} ({version})")
            continue
        major = int(match.group(1))
        examined.append(f"{candidate} ({version})")
        if major >= MIN_NODE_MAJOR:
            return candidate.resolve(), version

    detail = "; ".join(examined) if examined else "no Node executable found"
    raise DemoError(
        f"Node.js {MIN_NODE_MAJOR}+ is required; checked: {detail}. "
        "Install Node 22+ or set NODE_EXE to its executable path."
    )


def _cli_command(python: Path) -> list[str]:
    if os.name == "nt":
        script = VENV / "Scripts" / "parity.exe"
    else:
        script = VENV / "bin" / "parity"
    if script.is_file():
        return [str(script)]
    return [str(python), "-m", "parity_harness"]


def _run_demo(python: Path, node: Path) -> None:
    env = os.environ.copy()
    venv_bin = str(python.parent)
    env["PATH"] = os.pathsep.join(
        [venv_bin, str(node.parent), env.get("PATH", "")]
    )
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    cli = _cli_command(python)
    config = "examples/tokenizer/parity.yaml"

    print("\n== Environment ==")
    print(f"Python: {python} ({_python_version(python)})")
    print(f"Node:   {node} ({_probe([str(node), '--version'])})")
    print("Network: not used by the demo commands below.")

    print("\n== Doctor ==")
    _run([*cli, "doctor"], env=env)

    print("\n== Harness selftest ==")
    _run([*cli, "selftest"], env=env)

    print("\n== Ten cases against Python and Node ==")
    _run([*cli, "run", "--config", config, "--yes"], env=env)

    print("\n== Deliberate mutation must be detected ==")
    _run([*cli, "mutant", "--config", config, "--yes"], env=env)

    print("\n== Machine-readable report formats ==")
    with tempfile.TemporaryDirectory(prefix="parity-demo-reports-") as output:
        _run(
            [
                *cli,
                "run",
                "--config",
                config,
                "--report",
                "json",
                "--report",
                "junit",
                "--report",
                "sarif",
                "--output-dir",
                output,
                "--yes",
            ],
            env=env,
        )


def main() -> int:
    try:
        python = _ensure_venv()
        if _dependencies_are_ready(python):
            installer = "existing venv (dependency marker matched)"
        else:
            installer = _install_dependencies(python)
            _record_dependencies_ready()
        node, node_version = _find_node()
        print(f"Bootstrap complete: Python env ready; dependencies installed via {installer}.")
        print(f"Resolved compatible Node: {node_version}")
        _run_demo(python, node)
    except DemoError as exc:
        print(f"demo error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"demo error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
