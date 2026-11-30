from __future__ import annotations

import json
from pathlib import Path

from lxml import etree
from jsonschema import Draft4Validator, FormatChecker

from fakes import FakeWorker, case_file

from parity_harness.api import run
from parity_harness.cases import Case, load_cases
from parity_harness.config import load_config

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "tokenizer" / "parity.yaml"
SCHEMAS = ROOT / "tests" / "schemas"


def _reports() -> tuple[object, object, object]:
    config = load_config(EXAMPLE)
    cases = load_cases(EXAMPLE.parent / "cases.json", "exact").cases
    green = run(config, case_file(cases), [FakeWorker("py")], fail_fast=False)
    red = run(
        config,
        case_file(cases),
        [FakeWorker("py", outputs={"tokenize-unicode": ["wrong"]})],
        fail_fast=False,
    )
    skipped = Case(
        id="skipped-case", op="tokenize", input="x", expected=["x"], compare="exact",
        status="skipped", reason="not ready <&> yet",
    )
    with_skip = run(config, case_file([*cases, skipped]), [FakeWorker("py")], fail_fast=False)
    return green, red, with_skip


def test_sarif_green_and_divergence_validate_against_official_schema() -> None:
    schema_path = SCHEMAS / "sarif-schema-2.1.0.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft4Validator.check_schema(schema)
    validator = Draft4Validator(schema, format_checker=FormatChecker())
    green, red, with_skip = _reports()

    for report in (green, red, with_skip):
        instance = json.loads(report.to_sarif())
        errors = sorted(validator.iter_errors(instance), key=lambda error: list(error.path))
        assert errors == [], "\n".join(error.message for error in errors)


def test_junit_green_and_divergence_validate_against_jenkins_xunit_schema() -> None:
    schema_path = SCHEMAS / "junit-10.xsd"
    schema = etree.XMLSchema(etree.parse(str(schema_path)))
    green, red, with_skip = _reports()

    for report in (green, red, with_skip):
        root = etree.fromstring(report.to_junit().encode("utf-8"))
        assert schema.validate(root), str(schema.error_log)


def test_junit_with_control_characters_validates_against_schema() -> None:
    from parity_harness.compare import Difference
    from parity_harness.report import Comparison, Report

    schema = etree.XMLSchema(etree.parse(str(SCHEMAS / "junit-10.xsd")))
    report = Report(
        contract="c",
        contract_version=1,
        comparisons=[
            Comparison("a", "w", "error", error="\x1b[31mboom\x1b[0m\x01"),
            Comparison("b", "w", "diverged", difference=Difference("b", "f\x01", "x\x1b", "y")),
        ],
        errors=["harness \x1b[0m"],
    )
    root = etree.fromstring(report.to_junit().encode("utf-8"))
    assert schema.validate(root), str(schema.error_log)
