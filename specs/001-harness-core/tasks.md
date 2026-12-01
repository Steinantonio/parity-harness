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
| T-023 | Worker supervisor: spawn, NDJSON, order, timeout, kill tree | [x] | `supervisor.py`, `tests/test_supervisor.py`; Windows local and Linux/Windows CI 2026-12-01 (run 46556566631). Orphan grandchild 12.3s → 1.3s for a 1s timeout (AC-001-08). `taskkill` fallback untested |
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
| T-062 | Demo scripts (`demo.ps1`, `demo.sh`) with dependency bootstrap | [x] | Windows local; `demo.sh` on ubuntu-latest and `demo.ps1` on windows-latest green in CI run 46556566631 |
| T-063 | CI workflow: python, node, dotnet, cross-platform | [x] | First Actions run 46556566631 green on ubuntu-latest and windows-latest (2026-12-01); .NET worker deferred |
| T-064 | Benchmark: 100 cases × 3 workers | [ ] | NFR |
| T-065 | Release checklist and evidence log | [ ] | all |
| T-066 | `--non-interactive`, `--no-color`, `--quiet`, `--output-dir` | [ ] | AC-001-06 |
| T-067 | JUnit/SARIF schema validation in CI | [x] | vendored schemas; schema step green on both OSes in CI run 46556566631 |
| T-068 | No-flaky: 100 repeated runs, no retry | [ ] | NFR |
| T-069 | Public library API docs and example | [ ] | AC-001-14 |
| T-070 | PyPI package and five-minute quick start | [ ] | AC-001-12 |

## Phase P1 hardening — strict contract (2026-11-29)

Full suite: `python -m pytest -q -o addopts=` → `154 passed in 8.81s`. Evidence: `docs/evidence/AC-001-04.md`,
`AC-001-05.md`, `AC-001-07.md` (sections dated 2026-11-29).

| ID | Task | Status | AC |
|---|---|---|---|
| T-080 | Strict types: boolean never equals a number; `NaN` never matches | [x] | AC-001-05; `tests/test_compare.py::test_exact_rejects_bool_vs_number`, `test_exact_number_compares_by_value`, `test_exact_nan_diverges`, `test_ids_rejects_bool_vs_number`, `test_json_subset_rejects_bool_vs_number`, `test_tolerance_rejects_bool_vs_number`, `test_tolerance_nan_diverges` |
| T-081 | Missing `path` segment is a divergence; present `null` still matches | [x] | AC-001-05; `tests/test_compare.py::test_ids_missing_path_diverges_even_with_null_expectations`, `test_ids_missing_key_inside_projection_diverges`, `test_ids_present_null_value_still_matches`, `test_tolerance_missing_path_diverges` |
| T-082 | Case validation: strict keys, `reason` for non-active cases, ignored options rejected (exit `2`) | [x] | AC-001-05; `tests/test_cases.py::test_unknown_case_key_rejected`, `test_unknown_top_level_key_rejected`, `test_non_active_requires_reason`, `test_non_active_rejects_empty_reason`, `test_reason_on_active_rejected`, `test_string_fields_must_be_strings`, `test_path_ignored_option_rejected`, `test_mask_ignored_option_rejected`, `test_tolerance_ignored_option_rejected`, `test_bad_tolerance_rejected`, `test_versions_must_be_int_not_bool`; `tests/test_fingerprint.py::test_cases_fingerprint_changes_when_reason_changes` |
| T-083 | `cases.json` `contractVersion` gated before any case (exit `3`, `E_VERSION`) | [x] | AC-001-04; `tests/test_api.py::test_cases_version_mismatch_is_gated_before_any_case_runs`, `tests/test_cli.py::test_run_gates_cases_contract_version`, `test_gate_exits_three_on_cases_version_mismatch` |
| T-084 | `mutant` refuses a red baseline (exit `2`) | [x] | AC-001-07; `tests/test_mutant.py::test_red_baseline_blocks_the_mutant_run`, `test_case_filter_keeps_the_cases_file_version`; `tests/test_cli.py::test_mutant_on_red_baseline_fails` |
| T-085 | Zero executed cases is a config error (exit `2`); skip reasons reported in text, JSON and JUnit | [x] | AC-001-05; `tests/test_api.py::test_all_skipped_run_is_a_config_error`, `test_skip_reason_is_reported_next_to_an_active_match`; `tests/test_cli.py::test_run_all_skipped_is_config_error`, `test_run_prints_skip_reason`; `tests/test_report.py::test_junit_skipped_message_carries_the_reason` |

Open gaps carried to their ACs (not claimed done): AC-001-03 fail-fast does not name the second worker;
AC-001-08 POSIX process-group kill and Linux (T-023); AC-001-15 error-code comparison
(`docs/comparators.md` §6, planned).

## Phase P1.5 — Supervisor and robustness (Phase 2, 2026-11-30)

Full suite: `python -m pytest -q -o addopts=` → `239 passed in 14.48s`. `python -m pytest -q -o addopts= tests/test_supervisor.py`
→ `31 passed` (three runs: 8.18s, 8.05s, 8.04s). Evidence: `docs/evidence/AC-001-06.md`, `AC-001-08.md`,
`AC-001-11.md`, `AC-001-15.md` (sections dated 2026-11-30). Test files use the names below.

| ID | Task | Status | AC |
|---|---|---|---|
| T-090 | Byte framing: one stdout line at most 16 MiB, strict UTF-8, strict JSON (`NaN`/`Infinity` rejected) | [x] | AC-001-11; `tests/test_supervisor.py::test_invalid_utf8_is_protocol_error`, `test_oversize_line_is_protocol_error`, `test_non_finite_and_lone_surrogate_are_protocol_errors`; `tests/test_cases.py::test_non_standard_json_constants_are_config_errors`, `test_non_finite_and_lone_surrogate_in_cases_are_config_errors`, `test_non_utf8_cases_file_is_config_error` |
| T-091 | Strict response shape: `id`, bool `ok`, `error` object with string `code`, `describe` fields, int `contractVersion` | [x] | AC-001-11; `tests/test_supervisor.py::test_invalid_response_shape_is_protocol_error`, `test_invalid_contract_version_is_protocol_error`, `test_worker_level_error_is_not_fatal`, `test_unsolicited_output_is_attributed_to_previous_request`, `test_restart_with_changed_name_is_protocol_error` |
| T-092 | Process tree: Windows Job Object and POSIX process group kill on timeout and close; `close()` never blocks on an orphan pipe | [x] | AC-001-08; `tests/test_supervisor.py::test_timeout_kills_worker`, `test_orphan_grandchild_is_killed_within_timeout`, `test_unread_stdin_with_large_input_times_out` |
| T-093 | Restart policy: a fatal worker failure restarts the worker for the next case, `describe` re-checked, at most 3 restarts per run | [x] | AC-001-08; `tests/test_supervisor.py::test_timeout_restarts_worker_and_redescribes`, `test_restart_with_changed_contract_version_is_protocol_error`, `test_worker_is_abandoned_after_max_restarts` |
| T-094 | Bounded stderr tail: ANSI stripped, 8 KiB reads, 500 chars per entry, identical across runs | [x] | AC-001-08; `tests/test_supervisor.py::test_ansi_sequences_are_stripped_from_hint`, `test_huge_stderr_without_newline_is_bounded`, `test_stderr_hint_is_identical_across_runs` |
| T-095 | Config types checked; timeouts capped at 24h; non-UTF-8, unreadable or too-deep config/cases files are `E_CONFIG`; missing worker cwd is `E_CONFIG` | [x] | AC-001-15; `tests/test_config.py::test_bad_value_types_are_config_errors`, `test_cli_bad_value_types_exit_two_without_traceback`, `test_timeout_at_cap_is_accepted`, `test_non_utf8_config_is_config_error`, `test_deeply_nested_config_is_config_error`; `tests/test_cases.py::test_unreadable_cases_file_is_config_error`, `test_deeply_nested_cases_file_is_config_error`; `tests/test_supervisor.py::test_cwd_that_does_not_exist_is_config_error` |
| T-096 | CLI catch-all: unexpected exception is `E_INTERNAL`, exit `4` | [x] | AC-001-15; `tests/test_cli.py::test_unexpected_exception_exits_four_as_internal_error` |
| T-097 | Report sanitizing: ANSI-free stderr tail, XML-invalid characters escaped as `\xNN` in JUnit, `allow_nan=False` in JSON/SARIF | [x] | AC-001-06; `tests/test_report.py::test_junit_replaces_xml_invalid_characters`; `tests/test_report_schema.py::test_junit_with_control_characters_validates_against_schema`; `tests/test_cli.py::test_nan_in_report_difference_is_rejected` |

Linux verified in CI run 46556566631 (2026-12-01). Not claimed done: the `taskkill` fallback when the Job Object fails.
Windows only, pending the first GitHub Actions run.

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
