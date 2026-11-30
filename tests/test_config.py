from __future__ import annotations

from pathlib import Path

import pytest

from parity_harness.config import load_config
from parity_harness.errors import ParityError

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
