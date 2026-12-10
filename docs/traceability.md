# Traceability — requirement → criterion → evidence

- **Status:** living document
- **Owner:** orchestrator
- **Last updated:** 2026-12-10

A requirement without an acceptance criterion is a wish. A criterion without evidence is a claim. This table
keeps both honest.

## 1. Requirements to specs

| Requirement | Spec | Status |
|---|---|---|
| R-01 Config defines contract, workers and cases | SPEC-001 | approved |
| R-02 Same cases, every worker, same order | SPEC-001 | approved |
| R-03 Explicit, documented comparators | SPEC-001 | approved |
| R-04 Fail on first divergence, name case and field | SPEC-001 | approved |
| R-05 Gate on `contractVersion` before cases | SPEC-001 | approved |
| R-06 Prove the suite can fail (`mutant`) | SPEC-001 | approved |
| R-07 Windows and Linux, UTF-8 | SPEC-001 | approved |
| R-08 Five-minute demo, no keys | SPEC-001 | approved |
| R-09 JUnit and SARIF reports | SPEC-001 | approved |
| R-10 HTTP and MCP transports | SPEC-002 | not started |
| R-11 GitHub Action and native annotations | SPEC-002 | not started |
| R-12 Stable exit codes | SPEC-001 | approved |
| R-13 Plugin API | SPEC-003 | not started |
| R-14 Case generator, labeled | SPEC-003 | not started |
| R-15 Contract registry | SPEC-003 | not started |
| R-16 Versioned, semver-stable config | SPEC-003 | not started |
| R-17 Deterministic report and hashes | SPEC-001 | approved |
| R-18 `parity selftest` | SPEC-001 | approved |
| R-19 Error taxonomy and exit codes | SPEC-001 | approved |
| R-20 Library API (`run()` → `Report`) | SPEC-001 | approved |
| R-21 No-flaky and mutation score | SPEC-001 | approved |
| R-22 Security/trust boundary | SPEC-001 | approved |

## 2. SPEC-001 criteria to evidence

| AC | What it proves | Evidence | Status |
|---|---|---|---|
| AC-001-01 | `init` scaffolds a runnable project | `docs/evidence/AC-001-01.md` | done |
| AC-001-02 | Same cases, every worker, same order | `docs/evidence/AC-001-02.md` | done |
| AC-001-03 | Divergence names case and field | `docs/evidence/AC-001-03.md` (Phase 4 section, 2026-11-30) | done — fail-fast completes the current case on every worker (T-104); Windows local and Linux/Windows CI run 46767512008 (2026-12-01) |
| AC-001-04 | Version gate runs before cases | `docs/evidence/AC-001-04.md` | done |
| AC-001-05 | Comparators are explicit and validated | `docs/evidence/AC-001-05.md` (Phase 4 section, 2026-11-30; Phase 5 section, 2026-12-01) | done — error-code comparison (`comparators.md` §6) and `path` on `exact` implemented (T-102, T-103); property tests (`tests/test_compare_properties.py`, 13 properties) and 97 negative controls (`tests/data/negative_controls.json`) added 2026-12-01 (T-051, T-053); Windows local and Linux/Windows CI runs 46780356009 and 46780455737 (2026-12-02) |
| AC-001-06 | Reports are consumable | `docs/evidence/AC-001-06.md`, `tests/test_report_schema.py` | done — Windows 2026-11-30; Linux and Windows CI 2026-11-30 (schema step green) |
| AC-001-07 | Mutant proves the suite can fail | `docs/evidence/AC-001-07.md`; `docs/evidence/NFR-mutation.md` (comparator mutation gate, 2026-12-01) | done — T-052: gated 190/195 = 97.4% on `compare.py` (`scripts/mutation.py`, cosmic-ray 8.9.0); gate definition confirmed by the owner 2026-12-01 |
| AC-001-08 | Timeout and crash do not hang | `docs/evidence/AC-001-08.md` | done — Windows local (orphan grandchild: 12.3s → 1.3s for a 1s timeout) and Linux/Windows CI 2026-11-30 (`test_orphan_grandchild_is_killed_within_timeout` green on ubuntu-latest); `taskkill` fallback untested |
| AC-001-09 | Comparison core is deterministic | `docs/evidence/AC-001-09.md`, `tests/test_fingerprint.py` | done |
| AC-001-10 | UTF-8 and locale are explicit (amended 2026-12-09: the wire is UTF-8, the worker owns its own encoding) | `docs/evidence/AC-001-10.md`; `tests/test_supervisor.py::test_describe_and_run_unicode`, `test_worker_env_is_inherited_plus_overrides`, `test_naive_worker_fails_unicode_when_env_is_not_forced`, `test_example_worker_still_passes_after_removing_injection`; `tests/test_cli.py::test_doctor_console_encoding_is_informational`, `test_doctor_reports_inherited_encoding_vars`; selftest `worker-encoding-not-forced`; `cross-os-report` job in `.github/workflows/ci.yml` | done — the before/after pair is captured locally on Windows (2026-12-10, commits `25da3e2` and `cbe8ce7`); byte-identical reports evidenced in GitHub Actions run 46767512008 (2026-12-01, commit bdb727c); the amended tests have not run on Linux CI yet (owner push) |
| AC-001-11 | Worker protocol is request/response | `docs/evidence/AC-001-11.md` (Phase 2 section, 2026-11-30) | done |
| AC-001-12 | Five-minute demo | `docs/evidence/AC-001-12.md`; `docs/release-checklist.md` (package check, T-070) | partial for the package — built and `twine check` passed, clean-venv install verified (2026-12-01), not published (owner action); the demo: Windows local; `demo.sh` on ubuntu-latest and `demo.ps1` on windows-latest green in CI 2026-11-30 (whole job 1m18s, Phase 2 code); Phase 4 demo passes `--yes`, exit 0 on Windows (2026-11-30); Linux and Windows demo on Phase 4 code green in GitHub Actions run 46767512008 (2026-12-01, commit bdb727c) |
| AC-001-13 | Selftest proves the harness | `docs/evidence/AC-001-13.md` | done |
| AC-001-14 | Library and CLI agree | `docs/evidence/AC-001-14.md` (Phase 5 section, 2026-12-01); `docs/library.md`; `tests/test_library_doc.py` | done — library API docs (T-069) executed by the test suite, 2026-12-01 |
| AC-001-15 | Error taxonomy is explicit | `docs/evidence/AC-001-15.md` (exit codes incl. exit 4 catch-all, 2026-11-30; Phase 4 section, 2026-11-30) | done — error-code comparison implemented (2026-11-30); `gate` key removed (exit 2); `--max-payload` capped at 1 GiB; Windows local, Linux and Windows CI run 46767512008 (2026-12-01) |

## 3. Documentation evidence (v0.0)

| Artifact | Evidence | Status |
|---|---|---|
| Brief | `docs/brief.md` exists | done |
| Constitution | `specs/constitution.md` exists | done |
| Spec | `specs/001-harness-core/spec.md` exists | approved |
| Plan | `specs/001-harness-core/plan.md` exists | draft |
| Tasks | `specs/001-harness-core/tasks.md` exists | in progress |
| Current harness audit | `docs/research/0001-current-harness-audit.md` | done |
| Environment matrix | `docs/research/0002-environment-matrix.md` | draft |
| Case catalog | `docs/research/0003-case-catalog.md` | draft |
| Competitive landscape | `docs/research/0004-competitive-landscape.md` | draft |
| ADRs | `docs/adr/0001…0004` | done |
| Risks | `docs/risks.md` | done |
| Glossary | `docs/glossary.md` | done |
| LLM boundary | `docs/llm-role.md` | draft |
| Use cases | `docs/use-cases.md` | draft |
| Enterprise controls | `docs/enterprise-controls.md` | draft |
| Robustness contract | `docs/robustness.md` | draft |
| Waves | `docs/waves.md` | draft |

## 4. Rules

- A criterion moves to `done` only when the evidence file contains the command, the output and the date.
- A requirement that changes gets a new spec, not an edited row.
- A criterion that cannot be evidenced is removed or restated; it is never left as "done" in prose.
