# TASKS-001 — Harness core

- **Status:** in progress (Phase 4 verified on Linux and Windows in GitHub Actions run 46767512008 (2026-12-01, commit bdb727c); Phase 5 done locally on Windows (2026-12-01); 100-run stability green on Linux and Windows in GitHub Actions stability run 46780455737 (2026-12-02 UTC, commit 05b1711); open: PyPI publish by owner (T-070))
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
| T-023 | Worker supervisor: spawn, NDJSON, order, timeout, kill tree | [x] | `supervisor.py`, `tests/test_supervisor.py`; Windows local and Linux/Windows CI 2026-11-30 (run 46556566631). Orphan grandchild 12.3s → 1.3s for a 1s timeout (AC-001-08). `taskkill` fallback untested |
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
| T-051 | Property-based tests for comparators | [x] | AC-001-05; `tests/test_compare_properties.py`: 13 properties, 3 consecutive runs green (2026-12-01) |
| T-052 | Mutation score ≥ 80% for the comparator core | [x] | AC-001-07; `docs/evidence/NFR-mutation.md`: gated 190/195 = 97.4% on `compare.py` (2026-12-01); gate definition confirmed by the owner 2026-12-01 |
| T-053 | Negative controls: known-equal and known-different corpus | [x] | AC-001-05; `tests/data/negative_controls.json`, `tests/test_negative_controls.py`: 97 entries (2026-12-01) |

## Phase P3 — Falsifiability and CI

| ID | Task | Status | AC |
|---|---|---|---|
| T-060 | `parity mutant` with declared mutations | [x] | `mutant.py` (5 mutations), `tests/test_mutant.py` |
| T-061 | Mutant fixtures for every comparator | [x] | `tests/test_mutant.py` (exact, ids, json-subset, tolerance) |
| T-062 | Demo scripts (`demo.ps1`, `demo.sh`) with dependency bootstrap | [x] | Windows local; `demo.sh` on ubuntu-latest and `demo.ps1` on windows-latest green in CI run 46556566631 |
| T-063 | CI workflow: python, node, dotnet, cross-platform | [x] | First Actions run 46556566631 green on ubuntu-latest and windows-latest (2026-11-30); .NET worker deferred |
| T-064 | Benchmark: 100 cases × 3 workers | [x] | NFR; `docs/evidence/NFR-benchmark.md` (2026-12-01): 300 comparisons in 0.16s locally |
| T-065 | Release checklist and evidence log | [x] | all; `docs/release-checklist.md`; evidence log `docs/evidence/` |
| T-066 | `--yes` and `--output-dir` (narrowed 2026-11-30; `--non-interactive`, `--no-color`, `--quiet`, `--strict`, `--timestamp` deferred, not V1) | [x] | AC-001-06; `--yes`: `tests/test_cli.py::test_no_yes_and_no_tty_refuses_without_starting_workers`, `test_yes_prints_commands_to_stderr_and_keeps_stdout_json`; `--output-dir`: `tests/test_cli.py::test_cli_multiple_formats_require_output_dir`, `test_cli_writes_all_report_files` |
| T-067 | JUnit/SARIF schema validation in CI | [x] | vendored schemas; schema step green on both OSes in CI run 46556566631 |
| T-068 | No-flaky: 100 repeated runs, no retry | [x] | NFR; `docs/evidence/NFR-stability.md`: 100/100 iterations green, no retry, report identical, on ubuntu-latest and windows-latest (GitHub Actions stability run 46780455737 (2026-12-02 UTC, commit 05b1711)) |
| T-069 | Public library API docs and example | [x] | AC-001-14; `docs/library.md`, `tests/test_library_doc.py` (2026-12-01) |
| T-070 | PyPI package and five-minute quick start | [~] | AC-001-12; package built and `twine check` passed, clean-venv install verified (2026-12-01); not published (owner action) |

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

Open gaps carried to their ACs at the time (closed in Phase 4, see T-102 and T-104): AC-001-03 fail-fast did not
name the second worker; AC-001-15 error-code comparison was not implemented. AC-001-08 POSIX process-group kill
and Linux (T-023) remained open until the first CI run.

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

Linux verified in CI run 46556566631 (2026-11-30). Not claimed done: the `taskkill` fallback when the Job Object fails.
Windows only, pending the first GitHub Actions run.

## Phase P4 — Spec alignment (2026-11-30)

Decisions: `PLAN.md` "Phase 4 decisions (2026-11-30)". Local verification on Windows 10.0.19045, Python 3.12.10:
`python -m pytest -q -o addopts=` → `311 passed in 17.05s`; `parity selftest` → `selftest: 7/7 fixtures behaved as
expected`; `scripts/demo.ps1` exit 0. The cross-OS CI run is pending the owner's push. Evidence:
`docs/evidence/AC-001-03.md`, `AC-001-05.md`, `AC-001-06.md`, `AC-001-10.md`, `AC-001-12.md`, `AC-001-15.md`
(sections dated 2026-11-30). Test names below are from `tests/`.

| ID | Task | Status | AC |
|---|---|---|---|
| T-100 | Trust boundary: print each worker's id, argv, cwd, resolved executable and env overrides; prompt on a TTY; `E_CONFIG` without a TTY unless `--yes`; decline is exit `2`; `selftest` exempt | [x] | AC-001-08, Q-07, I-07; `tests/test_cli.py::test_no_yes_and_no_tty_refuses_without_starting_workers`, `test_yes_prints_commands_to_stderr_and_keeps_stdout_json`, `test_interactive_decline_exits_two`, `test_approval_list_shows_executable_and_sorted_env`, `test_approval_list_flags_a_missing_executable`, `test_doctor_does_not_find_a_command_only_in_the_harness_cwd` |
| T-101 | Executable resolution from worker cwd (paths with a separator) or worker `PATH` (bare names), never the harness cwd; the resolved path is spawned | [x] | AC-001-08, I-07; `tests/test_supervisor.py::test_resolve_executable_uses_worker_path_not_the_harness_cwd`, `test_resolve_executable_with_separator_is_relative_to_worker_cwd`, `test_spawn_does_not_run_a_planted_executable_from_the_harness_cwd`, `test_missing_executable_is_command_not_found` |
| T-102 | Error-case comparison: `compare: exact` + `path: error.code` compares `error.code` only; `ok: true` diverges; other cases keep `ok: false` as `E_WORKER` | [x] | AC-001-05, AC-001-15; `tests/test_api.py::test_error_case_matches_when_code_equals_and_message_differs`, `test_error_case_diverges_on_a_different_code`, `test_error_case_diverges_when_the_worker_returns_a_result`, `test_non_error_case_with_ok_false_is_worker_error_naming_the_code`; `tests/test_supervisor.py::test_ok_false_reply_is_a_typed_worker_error_reply`; `tests/test_cases.py::test_error_case_loads`, `test_invalid_error_case_declarations_are_config_errors`, `test_error_case_requires_expected` |
| T-103 | `path` on `exact` (extract, then `mask`); `path` still rejected on `json-subset` and `none` | [x] | AC-001-05; `tests/test_compare.py::test_exact_honours_path`, `test_exact_path_not_found_is_a_divergence`, `test_exact_masks_the_value_at_path`, `test_exact_path_to_a_masked_top_level_key_is_still_found`; `tests/test_cases.py::test_exact_accepts_a_normal_path`, `test_path_still_rejected_on_json_subset_and_none` |
| T-104 | Fail-fast completes the current case on every worker, so the report names every diverging worker | [x] | AC-001-03; `tests/test_api.py::test_fail_fast_finishes_the_case_on_every_worker`, `test_fail_fast_stops_before_the_next_case_after_an_error` |
| T-105 | Case line numbers for reports; SARIF physical location (cases file, line of case `id`) and worker as logical location; percent-encoded artifact uri | [x] | AC-001-06; `tests/test_cases.py::test_case_lines_for_the_example`, `test_case_line_skips_nested_id_keys_in_earlier_inputs`; `tests/test_fingerprint.py::test_cases_hash_ignores_layout_and_line_numbers`; `tests/test_report.py::test_sarif_has_physical_location_and_json_has_no_line_data`, `test_sarif_version_error_has_no_location`; `tests/test_cli.py::test_sarif_report_has_physical_location_and_validates`, `test_sarif_artifact_uri_is_percent_encoded`; `tests/test_report_schema.py::test_sarif_green_and_divergence_validate_against_official_schema` |
| T-106 | `report.formats` and `report.output` honoured when neither `--report` nor `--output-dir` is given; multi-format without output dir is `E_CONFIG` before any worker starts | [x] | AC-001-06; `tests/test_cli.py::test_run_uses_report_formats_from_config`, `test_run_writes_report_output_relative_to_config_dir`, `test_flags_override_report_config`, `test_report_flag_ignores_config_output`, `test_output_dir_alone_uses_config_formats`, `test_config_with_many_formats_and_no_output_is_config_error`, `test_many_config_formats_fail_before_any_worker_is_approved` |
| T-107 | `gate` config key removed (unknown key, exit `2`); `--lenient-stdout` removed; example config has no `gate` key | [x] | AC-001-15, AC-001-11; `tests/test_config.py::test_gate_key_is_rejected_as_unknown`, `test_example_config_has_no_gate_key` |
| T-108 | `--max-payload` on `run`, `gate`, `mutant`: positive integer bytes, default 16 MiB, capped at 1 GiB; oversize is `E_PROTOCOL` | [x] | AC-001-15, AC-001-11; `tests/test_cli.py::test_max_payload_makes_oversized_response_a_protocol_error`, `test_max_payload_must_be_a_positive_integer`, `test_max_payload_above_one_gib_is_rejected`; `tests/test_supervisor.py::test_max_payload_above_the_cap_is_rejected`, `test_oversize_line_is_protocol_error` |
| T-109 | Stdout reader failure is reported as `E_PROTOCOL` for the request, never as a timeout | [x] | AC-001-11; `tests/test_supervisor.py::test_stdout_reader_failure_fails_the_request_by_name` |
| T-110 | `parity explain` prints the comparator's blind spot (comparator, path, mask) | [x] | AC-001-05; `tests/test_explain.py::test_explain_shows_the_blind_spot`, `test_explain_blind_spot_names_masked_keys`, `test_render_case_shows_tolerance_and_mask` |
| T-111 | `parity doctor --config` validates config and cases, checks each worker executable without spawning it; console-encoding line is informational | [x] | AC-001-12, AC-001-10; `tests/test_cli.py::test_doctor_with_valid_config_checks_workers`, `test_doctor_names_a_missing_executable`, `test_doctor_reports_bad_config_as_fail`, `test_doctor_console_encoding_is_informational` |
| T-112 | Cross-OS byte-identical JSON report: CI uploads each OS's report; `cross-os-report` job runs `cmp` | [x] | AC-001-10; `.github/workflows/ci.yml`; `cmp` green in GitHub Actions run 46767512008 (2026-12-01, commit bdb727c) |
| T-113 | Demo passes `--yes` and still runs ten cases, selftest and the mutant green | [x] | AC-001-12; `scripts/demo.ps1` exit 0 (Windows); `demo.sh` and `demo.ps1` green in GitHub Actions run 46767512008 (2026-12-01, commit bdb727c) |

Open gaps not claimed done: AC-001-08 `taskkill` fallback; T-051, T-052, T-053, T-064, T-065, T-068, T-069, T-070.

## Phase P4 — Out of scope for SPEC-001

HTTP transport, MCP transport, GitHub Action, plugin API, case generator, contract registry. See SPEC-002
and SPEC-003 (not written yet).

## Definition of done for v0.1

- [ ] SPEC-001 approved.
- [ ] All AC-001-01…15 have evidence in `docs/evidence/`.
- [x] `parity selftest` is green (`selftest: 7/7 fixtures behaved as expected`, Windows, 2026-12-01).
- [ ] `parity mutant` fails when it should and passes when it should.
- [x] Mutation score for the comparator core is ≥ 80% (gated 97.4%, `docs/evidence/NFR-mutation.md`; gate definition confirmed by the owner 2026-12-01).
- [x] No flaky test; 100 repeated runs are green without retries on Linux and Windows (GitHub Actions stability run 46780455737 (2026-12-02 UTC, commit 05b1711), T-068).
- [ ] The library and the CLI produce the same report for the same inputs.
- [ ] The 10 invariants in `docs/robustness.md` are not violated.
- [ ] Demo runs on a clean clone, Windows and Linux, in under five minutes.
- [ ] No paid dependency, no secret, no network required for the core demo.
- [ ] README quick start matches the real commands.
