from __future__ import annotations

from pathlib import Path

import pytest

from parity_harness.cli import main
from parity_harness.config import load_config
from parity_harness.errors import ParityError
from parity_harness.scaffold import init_project


def test_init_creates_a_loadable_project(tmp_path: Path) -> None:
    result = init_project(tmp_path / "demo")
    relative = {path.relative_to(result.directory).as_posix() for path in result.files}
    assert relative == {
        "contract.md",
        "parity.yaml",
        "cases.json",
        "workers/python/worker.py",
        "workers/node/worker.mjs",
        "README.md",
    }
    config = load_config(result.directory / "parity.yaml")
    assert config.contract.name == "tokenizer"
    assert [worker.id for worker in config.workers] == ["py", "node"]


def test_init_refuses_to_overwrite(tmp_path: Path) -> None:
    target = tmp_path / "demo"
    target.mkdir()
    existing = target / "parity.yaml"
    existing.write_text("do not touch\n", encoding="utf-8")

    with pytest.raises(ParityError) as exc:
        init_project(target)

    assert exc.value.code.value == "E_CONFIG"
    assert existing.read_text(encoding="utf-8") == "do not touch\n"
    assert not (target / "contract.md").exists()


def test_init_then_run_is_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "demo"
    assert main(["init", str(target)]) == 0
    capsys.readouterr()

    code = main(["run", "--config", str(target / "parity.yaml"), "--yes"])
    out = capsys.readouterr().out

    assert code == 0
    assert "contract: tokenizer v1" in out
    assert "OK" in out
    assert "FAILED" not in out
