"""Negative-control corpus: hand-written known-equal / known-different pairs (T-053)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from parity_harness.cases import Case
from parity_harness.compare import compare

CORPUS_PATH = Path(__file__).parent / "data" / "negative_controls.json"
CORPUS: list[dict[str, Any]] = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
GROUPS = ("exact", "ids", "json-subset", "tolerance", "error-code")


def build_case(entry: dict[str, Any]) -> Case:
    fields = dict(entry["case"])
    fields["mask"] = tuple(fields.get("mask", ()))
    return Case(id=entry["name"], op="op", input=None, **fields)


def test_corpus_shape() -> None:
    names = [entry["name"] for entry in CORPUS]
    assert len(names) == len(set(names)), "duplicate control names"
    for entry in CORPUS:
        assert set(entry) == {"name", "case", "actual", "expect", "why"}, entry["name"]
        assert entry["expect"] in {"match", "diverge"}, entry["name"]
        assert entry["why"].strip(), entry["name"]


def test_corpus_size_and_balance() -> None:
    per_group = Counter(entry["name"].split("/")[0] for entry in CORPUS)
    for group in GROUPS:
        assert per_group[group] >= 12, group
        verdicts = {e["expect"] for e in CORPUS if e["name"].startswith(group + "/")}
        assert verdicts == {"match", "diverge"}, f"{group} needs both verdicts"


@pytest.mark.parametrize("entry", CORPUS, ids=[entry["name"] for entry in CORPUS])
def test_negative_control(entry: dict[str, Any]) -> None:
    difference = compare(build_case(entry), entry["actual"])
    if entry["expect"] == "match":
        assert difference is None, entry["why"]
    else:
        assert difference is not None, entry["why"]
        json.dumps([difference.expected, difference.actual], allow_nan=False)
