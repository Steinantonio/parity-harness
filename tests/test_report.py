from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

from fakes import FakeWorker, case_file

from parity_harness.api import run
from parity_harness.cases import Case, load_cases
from parity_harness.config import load_config

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "tokenizer" / "parity.yaml"


def load() -> tuple[object, tuple[Case, ...]]:
    config = load_config(EXAMPLE)
    cases = load_cases(EXAMPLE.parent / "cases.json", "exact").cases
    return config, cases


def test_json_is_deterministic_and_has_no_timestamp() -> None:
    config, cases = load()
    first = run(config, case_file(cases), [FakeWorker()]).to_json()
    second = run(config, case_file(cases), [FakeWorker()]).to_json()

    assert first == second
    assert "timestamp" not in first.lower()

    payload = json.loads(first)
    assert payload["ok"] is True
    assert payload["exitCode"] == 0
    assert len(payload["comparisons"]) == 10


def test_junit_names_the_failure() -> None:
    config, cases = load()
    report = run(
        config, case_file(cases), [FakeWorker(outputs={"tokenize-unicode": ["wrong"]})]
    )
    root = ET.fromstring(report.to_junit().encode("utf-8"))

    assert root.tag == "testsuite"
    assert root.get("failures") == "1"
    failure = root.find("./testcase[@name='tokenize-unicode']/failure")
    assert failure is not None
    assert "expected=" in (failure.get("message") or "")
    properties = {
        item.get("name"): item.get("value")
        for item in root.findall("./properties/property")
    }
    assert properties["contractHash"].startswith("sha256:")
    assert properties["casesHash"].startswith("sha256:")
    assert properties["workerContractVersion.fake"] == "1"


def test_junit_skipped_message_carries_the_reason() -> None:
    config, _ = load()
    skipped = Case(
        id="s", op="tokenize", input="x", expected=["x"], compare="exact",
        status="skipped", reason="not ready",
    )
    active = Case(id="a", op="tokenize", input="y", expected=["y"], compare="exact")
    report = run(config, case_file([skipped, active]), [FakeWorker()])
    root = ET.fromstring(report.to_junit())
    node = root.find("./testcase[@name='s']/skipped")
    assert node is not None
    assert node.get("message") == "skipped: not ready"


def test_junit_reports_version_gate_as_error() -> None:
    config, cases = load()
    root = ET.fromstring(run(config, case_file(cases), [FakeWorker(version=2)]).to_junit().encode("utf-8"))
    assert root.get("errors") == "1"
    assert root.find("./testcase[@name='version-gate']/error") is not None


def test_sarif_names_the_divergence() -> None:
    config, cases = load()
    report = run(
        config, case_file(cases), [FakeWorker(outputs={"tokenize-unicode": ["wrong"]})]
    )
    payload = json.loads(report.to_sarif())

    assert payload["version"] == "2.1.0"
    results = payload["runs"][0]["results"]
    assert len(results) == 1
    assert results[0]["ruleId"] == "E_DIVERGENCE"
    assert results[0]["level"] == "error"
    assert results[0]["properties"]["caseId"] == "tokenize-unicode"
    assert results[0]["properties"]["workerId"] == "fake"
    assert payload["runs"][0]["properties"]["contractHash"].startswith("sha256:")
    assert payload["runs"][0]["properties"]["casesHash"].startswith("sha256:")
    assert payload["runs"][0]["properties"]["workerContractVersions"] == {"fake": 1}


def test_sarif_reports_version_mismatch() -> None:
    config, cases = load()
    payload = json.loads(run(config, case_file(cases), [FakeWorker(version=2)]).to_sarif())
    results = payload["runs"][0]["results"]
    assert len(results) == 1
    assert results[0]["ruleId"] == "E_VERSION"


def test_junit_replaces_xml_invalid_characters() -> None:
    from parity_harness.report import Comparison, Report

    raw = "<ESC>[31mboom<ESC>[0m <SOH> <SUR> <FFFE>"
    raw = raw.replace("<ESC>", chr(0x1B)).replace("<SOH>", chr(1))
    raw = raw.replace("<SUR>", chr(0xD800)).replace("<FFFE>", chr(0xFFFE))
    expected = "\\x1b[31mboom\\x1b[0m \\x01 \\ud800 \\ufffe"
    report = Report(
        contract="c",
        contract_version=1,
        comparisons=[Comparison("a", "w", "error", error=raw)],
        errors=["bad " + chr(0) + " " + chr(0x1F)],
    )
    xml = report.to_junit()
    root = ET.fromstring(xml)
    assert expected in xml
    assert "bad \\x00 \\x1f" in xml
    assert root.find("testcase/error").get("message") == expected


def test_sarif_has_physical_location_and_json_has_no_line_data() -> None:
    config, cases = load()
    report = run(
        config,
        case_file(cases),
        [FakeWorker("py", outputs={"tokenize-unicode": ["wrong"]})],
        fail_fast=False,
    )
    line = next(case.line for case in cases if case.id == "tokenize-unicode")
    assert line is not None
    assert report.case_lines["tokenize-unicode"] == line

    payload = json.loads(report.to_sarif("examples/tokenizer/cases.json"))
    result = payload["runs"][0]["results"][0]
    assert result["ruleId"] == "E_DIVERGENCE"
    location = result["locations"][0]
    assert location["physicalLocation"] == {
        "artifactLocation": {"uri": "examples/tokenizer/cases.json"},
        "region": {"startLine": line},
    }
    assert location["logicalLocations"] == [{"name": "py", "kind": "module"}]

    no_uri = json.loads(report.to_sarif())["runs"][0]["results"][0]["locations"][0]
    assert "physicalLocation" not in no_uri
    assert no_uri["logicalLocations"][0]["name"] == "py"

    text = report.to_json()
    assert "startLine" not in text
    assert "cases.json" not in text
    assert "caseLines" not in text and "case_lines" not in text


def test_sarif_version_error_has_no_location() -> None:
    config, cases = load()
    report = run(config, case_file(cases), [FakeWorker(version=2)])
    results = json.loads(report.to_sarif("x.json"))["runs"][0]["results"]
    assert results
    assert all("locations" not in result for result in results)
