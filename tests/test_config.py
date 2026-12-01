from __future__ import annotations

from pathlib import Path

import pytest

from parity_harness.config import load_config
from parity_harness.errors import ErrorCode, ParityError

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "tokenizer" / "parity.yaml"


def test_load_example_config() -> None:
    config = load_config(EXAMPLE)
    assert config.contract.name == "tokenizer"
    assert config.contract.version == 1
    assert [worker.id for worker in config.workers] == ["py", "node"]
    assert config.cases.file == "cases.json"
    assert config.cases.default_compare == "exact"
    assert config.contract_hash is not None
    assert config.contract_hash.startswith("sha256:")


def test_unknown_top_level_key_fails(tmp_path: Path) -> None:
    path = tmp_path / "parity.yaml"
    path.write_text(
        """
schemaVersion: 1
contract:
  name: tokenizer
  version: 1
  source: contract.md
workers:
  - id: py
    command: [python, worker.py]
cases:
  file: cases.json
unknown: true
""".strip(),
        encoding="utf-8",
    )
    with pytest.raises(ParityError) as exc:
        load_config(path)
    assert exc.value.code.value == "E_CONFIG"
    assert "unknown" in str(exc.value)


def test_duplicate_worker_id_fails(tmp_path: Path) -> None:
    path = tmp_path / "parity.yaml"
    path.write_text(
        """
schemaVersion: 1
contract:
  name: tokenizer
  version: 1
  source: contract.md
workers:
  - id: py
    command: [python, worker.py]
  - id: py
    command: [python, worker.py]
cases:
  file: cases.json
""".strip(),
        encoding="utf-8",
    )
    with pytest.raises(ParityError) as exc:
        load_config(path)
    assert "duplicate worker id" in str(exc.value)


_BASE_CONFIG = """
schemaVersion: 1
contract:
  name: tokenizer
  version: 1
  source: contract.md
workers:
  - id: py
    command: [python, worker.py]
cases:
  file: cases.json
"""


def _write_config(tmp_path: Path, text: str) -> Path:
    (tmp_path / "contract.md").write_text("contract", encoding="utf-8")
    path = tmp_path / "parity.yaml"
    path.write_text(text.strip(), encoding="utf-8", newline="\n")
    return path


BAD_CONFIGS = {
    "version-abc": _BASE_CONFIG.replace("version: 1", "version: abc"),
    "version-true": _BASE_CONFIG.replace("version: 1", "version: true"),
    "version-float": _BASE_CONFIG.replace("version: 1", "version: 1.9"),
    "name-list": _BASE_CONFIG.replace("name: tokenizer", "name: [a]"),
    "default-compare-list": _BASE_CONFIG + "  defaultCompare: [exact]\n",
    "timeout-zero": _BASE_CONFIG.replace("worker.py]", "worker.py]\n    timeout: 0"),
    "timeout-negative": _BASE_CONFIG.replace("worker.py]", "worker.py]\n    timeout: -1"),
    "timeout-true": _BASE_CONFIG.replace("worker.py]", "worker.py]\n    timeout: true"),
    "timeout-nan": _BASE_CONFIG.replace("worker.py]", "worker.py]\n    timeout: .nan"),
    "timeout-fast": _BASE_CONFIG.replace("worker.py]", "worker.py]\n    timeout: fast"),
    "worker-id-int": _BASE_CONFIG.replace("id: py", "id: 7"),
    "worker-cwd-list": _BASE_CONFIG.replace("worker.py]", "worker.py]\n    cwd: [x]"),
    "command-part-int": _BASE_CONFIG.replace("[python, worker.py]", "[python, 3]"),
    "formats-list-item": _BASE_CONFIG + "report:\n  formats: [[text]]\n",
    "output-list": _BASE_CONFIG + "report:\n  output: [x]\n",
}


def test_base_config_loads(tmp_path: Path) -> None:
    assert load_config(_write_config(tmp_path, _BASE_CONFIG)).contract.version == 1


@pytest.mark.parametrize("name", sorted(BAD_CONFIGS))
def test_bad_value_types_are_config_errors(tmp_path: Path, name: str) -> None:
    path = _write_config(tmp_path, BAD_CONFIGS[name])
    with pytest.raises(ParityError) as exc:
        load_config(path)
    assert exc.value.code.value == "E_CONFIG"


@pytest.mark.parametrize("name", sorted(BAD_CONFIGS))
def test_cli_bad_value_types_exit_two_without_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    from parity_harness.cli import main

    path = _write_config(tmp_path, BAD_CONFIGS[name])
    assert main(["run", "--config", str(path), "--yes"]) == 2
    assert "Traceback" not in capsys.readouterr().err


# -- Phase 2 review fixes -------------------------------------------------------

_WORKER_LINE = "    command: [python, worker.py]"
REVIEW_BAD_CONFIGS = {
    "timeout-above-cap-minutes": _BASE_CONFIG.replace("worker.py]", "worker.py]\n    timeout: 100000m"),
    "timeout-above-cap-number": _BASE_CONFIG.replace("worker.py]", "worker.py]\n    timeout: 86401"),
    "env-empty-key": _BASE_CONFIG.replace("worker.py]", 'worker.py]\n    env: {"": x}'),
    "env-equals-key": _BASE_CONFIG.replace("worker.py]", 'worker.py]\n    env: {"A=B": x}'),
    "env-nul-key": _BASE_CONFIG.replace("worker.py]", 'worker.py]'+chr(10)+r'    env: {"A\0B": x}'),
    "env-nul-value": _BASE_CONFIG.replace("worker.py]", 'worker.py]'+chr(10)+r'    env: {A: "x\0y"}'),
    "command-nul": _BASE_CONFIG.replace("[python, worker.py]", r'["py\0thon", worker.py]'),
    "cwd-nul": _BASE_CONFIG.replace("worker.py]", 'worker.py]'+chr(10)+r'    cwd: "a\0b"'),
}


@pytest.mark.parametrize("name", sorted(REVIEW_BAD_CONFIGS))
def test_review_bad_configs_are_config_errors(tmp_path: Path, name: str) -> None:
    with pytest.raises(ParityError) as exc:
        load_config(_write_config(tmp_path, REVIEW_BAD_CONFIGS[name]))
    assert exc.value.code.value == "E_CONFIG"


def test_timeout_at_cap_is_accepted(tmp_path: Path) -> None:
    text = _BASE_CONFIG.replace("worker.py]", "worker.py]" + chr(10) + "    timeout: 86400")
    config = load_config(_write_config(tmp_path, text))
    assert config.workers[0].timeout == 86400


def test_non_utf8_config_is_config_error(tmp_path: Path) -> None:
    path = _write_config(tmp_path, _BASE_CONFIG)
    path.write_bytes(b"schemaVersion: 1\n# \xff\xfe\n")
    with pytest.raises(ParityError) as exc:
        load_config(path)
    assert exc.value.code.value == "E_CONFIG"
    assert "parity.yaml" in str(exc.value)


def test_deeply_nested_config_is_config_error(tmp_path: Path) -> None:
    path = _write_config(tmp_path, _BASE_CONFIG)
    path.write_text("a: " + "[" * 100000 + "]" * 100000 + "\n", encoding="utf-8")
    with pytest.raises(ParityError) as exc:
        load_config(path)
    assert exc.value.code.value == "E_CONFIG"


def test_gate_key_is_rejected_as_unknown(tmp_path: Path) -> None:
    path = _write_config(tmp_path, _BASE_CONFIG + "gate:\n  failOn: [divergence]\n")
    with pytest.raises(ParityError) as exc:
        load_config(path)
    assert exc.value.code == ErrorCode.CONFIG
    assert "unknown key" in str(exc.value)
    assert "gate" in str(exc.value)


def test_example_config_has_no_gate_key() -> None:
    assert "gate" not in Path("examples/tokenizer/parity.yaml").read_text(encoding="utf-8")
    load_config("examples/tokenizer/parity.yaml")
