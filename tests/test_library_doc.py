"""The code blocks in docs/library.md marked `<!-- tested -->` must run and pass."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "library.md"
BLOCK = re.compile(r"<!-- tested -->\s*```python\n(.*?)```", re.DOTALL)


def _blocks() -> list[str]:
    return BLOCK.findall(DOC.read_text(encoding="utf-8"))


def test_doc_has_tested_blocks() -> None:
    assert _blocks()


@pytest.mark.parametrize("code", _blocks())
def test_tested_block_runs_green(code: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)
    scripts = str(Path(sys.executable).parent)
    monkeypatch.setenv("PATH", scripts + os.pathsep + os.environ.get("PATH", ""))
    namespace: dict[str, object] = {"__name__": "__doc_example__"}
    exit_code: object = 0
    try:
        exec(compile(code, str(DOC), "exec"), namespace)  # noqa: S102 - our own doc
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code == 0
    report = namespace["report"]
    assert report.ok  # type: ignore[attr-defined]
