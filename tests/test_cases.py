from __future__ import annotations

from pathlib import Path

import pytest

from parity_harness.cases import load_cases
from parity_harness.errors import ParityError

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "tokenizer" / "cases.json"


def test_load_example_cases() -> None:
    case_file = load_cases(EXAMPLE, default_compare="exact")
    assert case_file.contract_version == 1
    assert len(case_file.cases) == 10
    assert case_file.cases[0].id == "tokenize-basic"
    assert case_file.cases[0].source == "hand"


def test_reference_case_requires_review(tmp_path: Path) -> None:
    path = tmp_path / "cases.json"
    path.write_text(
        """
{
  "schemaVersion": 1,
  "contractVersion": 1,
  "cases": [
    {
      "id": "generated",
      "op": "tokenize",
      "input": "x",
      "expected": ["x"],
      "compare": "exact",
      "source": "llm"
    }
  ]
}
""".strip(),
        encoding="utf-8",
    )
    with pytest.raises(ParityError) as exc:
        load_cases(path, default_compare="exact")
    assert "reviewedBy" in str(exc.value)


def test_tolerance_case_requires_tolerance(tmp_path: Path) -> None:
    path = tmp_path / "cases.json"
    path.write_text(
        """
{
  "schemaVersion": 1,
  "contractVersion": 1,
  "cases": [
    {
      "id": "score",
      "op": "score",
      "input": "x",
      "expected": 1.0,
      "compare": "tolerance"
    }
  ]
}
""".strip(),
        encoding="utf-8",
    )
    with pytest.raises(ParityError) as exc:
        load_cases(path)
    assert "tolerance is required" in str(exc.value)
