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
| T-015 | Owner review of SPEC-001 | [x] | approved 2026-11-24; external review deferred |
| T-016 | Close blocking questions Q-01…Q-07 | [x] | decisions in spec §8 |
| T-017 | Approve SPEC-001 | [x] | status changes to `approved` |
| T-018 | Write `docs/robustness.md` (10 invariants, error taxonomy, V1 cut) | [x] | file exists |
| T-019 | Write `docs/waves.md` (Wave 0–6 scopes) | [x] | file exists |

## Phase P1 — Skeleton and protocol

| ID | Task | Status | AC |
|---|---|---|---|
| T-020 | Create package skeleton and `parity` entry point | [x] | `pyproject.toml`, `src/parity_harness/` |
| T-021 | Config loader with strict unknown-key rejection | [x] | `config.py`, `tests/test_config.py` |
| T-022 | Case loader with schema validation | [x] | `cases.py`, `tests/test_cases.py` |
| T-023 | Worker supervisor: spawn, NDJSON, order, timeout, kill tree | [x] | `supervisor.py`, `tests/test_supervisor.py` |
| T-024 | `describe`/`run` protocol client | [x] | `supervisor.py`, `tests/test_supervisor.py` |
| T-025 | Python demo worker (tokenize/search) | [x] | `examples/tokenizer/workers/python/worker.py` |
| T-026 | Node demo worker (tokenize/search) | [x] | `examples/tokenizer/workers/node/worker.mjs` |
| T-027 | `parity init` scaffold | [x] | `scaffold.py`, `tests/test_scaffold.py`; init → run green |
| T-028 | `parity doctor` | [x] | `cli.py` `_doctor`, 4 checks green |
| T-029 | Text report with first-divergence naming | [x] | `report.py`, `tests/test_api.py` |
| T-030 | Determinism test and UTF-8 test | [x] | `tests/test_report.py` (byte-identical JSON), `tests/test_supervisor.py` (UTF-8) |
| T-031 | Error taxonomy and exit codes `0/1/2/3/4` | [x] | `errors.py`, `tests/test_errors.py` |
| T-032 | `parity selftest` fixture repo and runner | [x] | `selftest.py`, `tests/test_selftest.py` |
| T-033 | Deterministic report with contract/case hashes and worker contract versions | [x] | `fingerprint.py`, `tests/test_fingerprint.py`, `Report` metadata |
| T-034 | Library API skeleton (`run()` → `Report`) | [x] | `api.py`, `tests/test_api.py` |

## Phase P2 — Comparison and reports

| ID | Task | Status | AC |
|---|---|---|---|
| T-040 | Comparator registry and `ids` | [x] | `compare.py`, `tests/test_compare.py` |
| T-041 | Comparator `exact` | [x] | `compare.py`, `tests/test_compare.py` |
| T-042 | Comparator `json-subset` | [x] | `compare.py`, `tests/test_compare.py` |
| T-043 | Comparator `tolerance` | [x] | `compare.py`, `tests/test_compare.py` |
| T-044 | Defer `unordered-set` / `multiset` to SPEC-002 | [x] | scope decision |
| T-045 | JSON report | [x] | `report.py` `to_json`, `tests/test_report.py` |
| T-046 | JUnit XML report | [x] | `report.py` `to_junit`, `tests/test_report.py` |
| T-047 | SARIF report | [x] | `report.py` `to_sarif`, `tests/test_report.py` |
| T-048 | `parity gate` | [x] | `gate.py`; `parity gate` exits 0 with 2 workers |
| T-049 | `parity explain <case>` | [x] | `explain.py`, `tests/test_explain.py` |
| T-050 | `mask` for volatile fields | [x] | `compare.py`, `tests/test_compare.py` |
| T-051 | Property-based tests for comparators | [ ] | AC-001-05 |
| T-052 | Mutation score ≥ 80% for the comparator core | [ ] | AC-001-07 |
| T-053 | Negative controls: known-equal and known-different corpus | [ ] | AC-001-05 |

## Phase P3 — Falsifiability and CI

| ID | Task | Status | AC |
|---|---|---|---|
| T-060 | `parity mutant` with declared mutations | [x] | `mutant.py` (5 mutations), `tests/test_mutant.py` |
| T-061 | Mutant fixtures for every comparator | [x] | `tests/test_mutant.py` (exact, ids, json-subset, tolerance) |
| T-062 | Demo scripts (`demo.ps1`, `demo.sh`) with dependency bootstrap | [~] | Windows end-to-end passed; true Linux run pending |
| T-063 | CI workflow: python, node, dotnet, cross-platform | [~] | Windows/Linux matrix and develop trigger configured; Actions run pending; .NET worker deferred |
| T-064 | Benchmark: 100 cases × 3 workers | [ ] | NFR |
| T-065 | Release checklist and evidence log | [ ] | all |
| T-066 | `--non-interactive`, `--no-color`, `--quiet`, `--output-dir` | [ ] | AC-001-06 |
| T-067 | JUnit/SARIF schema validation in CI | [~] | vendored schemas + local tests pass; first Actions run pending |
| T-068 | No-flaky: 100 repeated runs, no retry | [ ] | NFR |
| T-069 | Public library API docs and example | [ ] | AC-001-14 |
| T-070 | PyPI package and five-minute quick start | [ ] | AC-001-12 |

## Phase P4 — Out of scope for SPEC-001

HTTP transport, MCP transport, GitHub Action, plugin API, case generator, contract registry. See SPEC-002
and SPEC-003 (not written yet).

## Definition of done for v0.1

- [ ] SPEC-001 approved.
- [ ] All AC-001-01…15 have evidence in `docs/evidence/`.
- [ ] `parity selftest` is green.
- [ ] `parity mutant` fails when it should and passes when it should.
- [ ] Mutation score for the comparator core is ≥ 80%.
- [ ] No flaky test; 100 repeated runs are green without retries.
- [ ] The library and the CLI produce the same report for the same inputs.
- [ ] The 10 invariants in `docs/robustness.md` are not violated.
- [ ] Demo runs on a clean clone, Windows and Linux, in under five minutes.
- [ ] No paid dependency, no secret, no network required for the core demo.
- [ ] README quick start matches the real commands.
