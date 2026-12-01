# Specs — index and status

Spec-driven delivery for `parity-harness`. Only approved specs can be implemented. A spec is approved when
its acceptance criteria are testable, its scope is closed, and its blocking questions are resolved.

## Artifact chain

```
brief → constitution → spec → plan → tasks → red test → implementation → validation → evidence
```

| Artifact | Answers | Owner |
|---|---|---|
| [`docs/brief.md`](../docs/brief.md) | Why does this exist | architect |
| [`specs/constitution.md`](constitution.md) | What is never negotiable | architect |
| `specs/NNN-*/spec.md` | What must be true | architect |
| `specs/NNN-*/plan.md` | How, in which order | architect |
| `specs/NNN-*/tasks.md` | What is the next step | conformance engineer |
| `docs/evidence/` | How do we know | everyone |

## Status

| Spec | Title | Status | Requirements | Phase |
|---|---|---|---|---|
| SPEC-001 | Harness core | **approved** | R-01…R-09, R-12, R-17…R-22 | v0.1 |
| SPEC-002 | CI and transports | not started | R-09…R-12 | v0.2 |
| SPEC-003 | Ecosystem and plugins | not started | R-13…R-16 | v0.3 |

## Requirements

| ID | Requirement | Spec |
|---|---|---|
| R-01 | A user can define a contract, workers and cases in one config file | SPEC-001 |
| R-02 | The harness runs the same cases against every worker, in the same order | SPEC-001 |
| R-03 | The harness compares outputs with explicit, documented comparators | SPEC-001 |
| R-04 | The harness fails on the first divergence and names the case and field | SPEC-001 |
| R-05 | The harness gates on `contractVersion` before running cases | SPEC-001 |
| R-06 | The harness proves it can fail, via a mutant mode | SPEC-001 |
| R-07 | The harness runs on Windows and Linux with UTF-8 | SPEC-001 |
| R-08 | A stranger can run the demo in under five minutes, with no keys | SPEC-001 |
| R-09 | Reports are consumable by CI (JUnit XML, SARIF) | SPEC-002 |
| R-10 | HTTP and MCP transports are first-class | SPEC-002 |
| R-11 | A GitHub Action wraps the CLI | SPEC-002 |
| R-12 | The harness exposes stable exit codes | SPEC-002 |
| R-13 | Third parties can add comparators and reporters | SPEC-003 |
| R-14 | A case generator can propose cases, labeled by source | SPEC-003 |
| R-15 | A contract registry can index published contracts | SPEC-003 |
| R-16 | The config schema is versioned and semver-stable | SPEC-003 |

## Approval rules

- A spec starts as `draft`.
- It becomes `approved` when every acceptance criterion is testable and every blocking question is closed.
- It becomes `implemented` when every criterion has evidence in `docs/evidence/`.
- A spec that changes behavior after approval is a new spec, not an edit.

## Change log

| Date | Change | Reason | Approver |
|---|---|---|---|
| 2026-11-21 | SPEC-001 created as draft | Initial documentation-first pass | pending |
| 2026-11-30 | SPEC-001 amended (Phase 4): Q-02, Q-07; `--lenient-stdout` and `gate.failOn` removed; error-case and `path` on `exact` rules | Align spec with the implementation; owner decisions of 2026-11-29 | owner |
