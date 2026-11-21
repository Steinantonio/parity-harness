# TASKS-001 — Harness core

- **Status:** in progress (documentation phase)
- **Owner:** conformance engineer
- **Spec:** [`spec.md`](spec.md)
- **Plan:** [`plan.md`](plan.md)

Legend: `[x]` done, `[~]` in progress, `[ ]` pending, `[!]` blocked.

## Phase P0 — Documentation

| ID | Task | Status | Evidence |
|---|---|---|---|
| T-001 | Write `docs/brief.md` | [x] | file exists |
| T-002 | Ratify `specs/constitution.md` | [x] | file exists |
| T-003 | Write SPEC-001 | [x] | file exists |
| T-004 | Write PLAN-001 | [x] | file exists |
| T-005 | Audit the reference harness | [x] | `docs/research/0001-current-harness-audit.md` |
| T-006 | Define the environment matrix | [x] | `docs/research/0002-environment-matrix.md` |
| T-007 | Catalog the proving cases | [x] | `docs/research/0003-case-catalog.md` |
| T-008 | ADR-0001 docs-first | [x] | `docs/adr/0001-docs-first-reference-demo.md` |
| T-009 | ADR-0002 worker protocol | [x] | `docs/adr/0002-worker-protocol.md` |
| T-010 | ADR-0003 vectors and comparators | [x] | `docs/adr/0003-vector-format-and-comparators.md` |
| T-011 | ADR-0004 report and CI gate | [x] | `docs/adr/0004-report-format-and-ci-gate.md` |
| T-012 | Risk register and glossary | [x] | `docs/risks.md`, `docs/glossary.md` |
| T-013 | Traceability matrix | [x] | `docs/traceability.md` |
| T-014 | Issue templates and contributing guide | [x] | `.github/ISSUE_TEMPLATE/`, `CONTRIBUTING.md` |
| T-015 | External review of SPEC-001 (3 reviewers) | [ ] | review notes in `docs/evidence/` |
| T-016 | Close blocking questions Q-01…Q-07 | [ ] | decisions in spec §8 |
| T-017 | Approve SPEC-001 | [ ] | status changes to `approved` |

## Phase P1 — Skeleton and protocol

| ID | Task | Status | AC |
|---|---|---|---|
| T-020 | Create package skeleton and `parity` entry point | [ ] | AC-001-01 |
| T-021 | Config loader with strict unknown-key rejection | [ ] | AC-001-01 |
| T-022 | Case loader with schema validation | [ ] | AC-001-05 |
| T-023 | Worker supervisor: spawn, NDJSON, order, timeout, kill tree | [ ] | AC-001-08, 11 |
| T-024 | `describe`/`run` protocol client | [ ] | AC-001-11 |
| T-025 | Python demo worker (tokenize/search) | [ ] | AC-001-01 |
| T-026 | Node demo worker (tokenize/search) | [ ] | AC-001-01 |
| T-027 | `parity init` scaffold | [ ] | AC-001-01 |
| T-028 | `parity doctor` | [ ] | AC-001-10 |
| T-029 | Text report with first-divergence naming | [ ] | AC-001-03 |
| T-030 | Determinism test and UTF-8 test | [ ] | AC-001-09, 10 |

## Phase P2 — Comparison and reports

| ID | Task | Status | AC |
|---|---|---|---|
| T-040 | Comparator registry and `ids` | [ ] | AC-001-05 |
| T-041 | Comparator `exact` | [ ] | AC-001-05 |
| T-042 | Comparator `json-subset` | [ ] | AC-001-05 |
| T-043 | Comparator `tolerance` | [ ] | AC-001-05 |
| T-044 | Comparator `unordered-set` + `multiset` decision | [ ] | AC-001-05 |
| T-045 | JSON report | [ ] | AC-001-06 |
| T-046 | JUnit XML report | [ ] | AC-001-06 |
| T-047 | SARIF report | [ ] | AC-001-06 |
| T-048 | `parity gate` | [ ] | AC-001-04 |
| T-049 | `parity explain <case>` | [ ] | AC-001-05 |

## Phase P3 — Falsifiability and CI

| ID | Task | Status | AC |
|---|---|---|---|
| T-060 | `parity mutant` with three mutations | [ ] | AC-001-07 |
| T-061 | Mutant fixtures for every comparator | [ ] | AC-001-07 |
| T-062 | Demo scripts (`demo.ps1`, `demo.sh`) | [ ] | AC-001-12 |
| T-063 | CI workflow: python, node, dotnet, cross-platform | [ ] | AC-001-10 |
| T-064 | Benchmark: 100 cases × 3 workers | [ ] | NFR |
| T-065 | Release checklist and evidence log | [ ] | all |

## Phase P4 — Out of scope for SPEC-001

HTTP transport, MCP transport, GitHub Action, plugin API, case generator, contract registry. See SPEC-002
and SPEC-003 (not written yet).

## Definition of done for v0.1

- [ ] SPEC-001 approved.
- [ ] All AC-001-01…12 have evidence in `docs/evidence/`.
- [ ] `parity mutant` fails when it should and passes when it should.
- [ ] Demo runs on a clean clone, Windows and Linux, in under five minutes.
- [ ] No paid dependency, no secret, no network required for the core demo.
- [ ] README quick start matches the real commands.
