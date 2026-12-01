# Active work — Phase 2: supervisor and robustness

## Objective

Phase 1 (false greens) is committed (73f6111). Phase 2 hardens the OS-facing supervisor and the
error paths so a broken worker or config never hangs, never cascades into misleading errors and
never produces an invalid report or the wrong exit code. Then: first Linux CI run (Phase 3), spec
alignment (Phase 4), v0.1 close-out (Phase 5, including T-068). Do not push to a remote.

## Phase 2 decisions (2026-11-30)

- Process tree: Windows workers run inside a Job Object (kill-on-close, terminated on timeout and
  close); POSIX workers start in a new session and the whole process group is killed. Killing works
  even when the direct child already exited and a grandchild still holds a pipe.
- `close()` never blocks on a pipe still held by an orphan.
- Fatal worker failures (timeout, EOF, invalid JSON, wrong id, oversized line, invalid UTF-8,
  invalid response shape) leave the worker unusable; under `--all` the next case restarts it
  (fresh process, `describe` re-checked). At most 3 restarts per worker per run; after that the
  remaining cases for that worker are errors naming the first failure. Assumption stated to the
  owner; reversible.
- Worker stdout is read as bytes: one line at most 16 MiB (constant for now; `--max-payload` is
  Phase 4), strict UTF-8, strict JSON (`NaN`/`Infinity` rejected). `cases.json` is parsed strictly too.
- Response shape is strict: `id` equals the request id string; `ok` is a bool; `ok: false` needs an
  `error` object with a string `code`; `describe` needs a string `name`, an int (not bool)
  `contractVersion` and a list-of-strings `capabilities`. Violations are `E_PROTOCOL`.
- ANSI escape sequences are stripped from the stderr tail; JUnit text and attributes replace
  XML-invalid control characters with a visible `\xNN`; JSON/SARIF reports use `allow_nan=False`.
- `parity.yaml` values are type-checked (strings, ints not bools, positive timeouts, string
  `defaultCompare`); any remaining unexpected exception in the CLI is `E_INTERNAL`, exit 4.

## Phase 2 tasks

| # | Task | Files | Status |
|---|---|---|---|
| 2.1 | Supervisor: process tree, non-blocking close, byte framing, strict protocol, restart policy | `supervisor.py`, `tests/test_supervisor.py`, `tests/fixtures/` | done |
| 2.2 | Config types, strict JSON in cases, CLI catch-all exit 4, report sanitizing | `config.py`, `cases.py`, `cli.py`, `report.py`, related tests | done |
| 2.3 | Verify with the reproduction probes; independent review | — | done |
| 2.4 | Docs, evidence (AC-001-06, -08, -11, -15), tasks, traceability; commit | docs | done (commit by orchestrator) |

State after Phase 2 (2026-11-30): `python -m pytest -q -o addopts=` → `239 passed in 14.48s`;
`tests/test_supervisor.py` → `31 passed` in three consecutive runs; `parity selftest` → `7/7 fixtures behaved as
expected`; `scripts/demo.ps1` exit 0 on Windows 10.0.19045, Python 3.12.10. Verified on Windows: a worker whose
orphan grandchild holds stdout no longer makes a 1s timeout take 12.3s (now 1.3s), and a fatal worker failure
under `--all` no longer cascades into later cases. Not verified: POSIX process-group kill (`start_new_session` +
`os.killpg`), the `taskkill` fallback when the Job Object fails, and Linux overall; these wait for the first
GitHub Actions run (Phase 3, owner pushes). Still open for Phase 4 (owner-approved): printing worker commands and
`--yes`, error-code comparison, `report.formats`/`report.output`, removing `gate.failOn` and `--lenient-stdout`,
fail-fast naming the second worker (AC-001-03), doctor checks, SARIF locations.

## Phase 1 decisions (still in force)

- Phase 0 done: history rewritten with the personal author e-mail; `docs/marketing/` removed from
  history and ignored (kept locally). Local backup branches `backup/pre-rewrite-*` still hold the
  old history until the owner deletes them; never push them.
- Phase 4 decisions approved by the owner (2026-11-29): always print worker commands and require
  `--yes` without an interactive terminal; implement error-code comparison; implement
  `report.formats`/`report.output`; remove `gate.failOn` and `--lenient-stdout` from V1.
- A mutant check is only meaningful on a green baseline. A red or erroring baseline is exit 2.
- `cases.json` `contractVersion` is part of the version gate (exit 3), like the workers.
- Comparators never treat `true`/`false` as numbers. `1` and `1.0` stay equal (number by value).
- A path that does not exist in the output is a divergence, not `null`.
- A run that executes zero cases (all skipped/waived) is `E_CONFIG`, exit 2: it proved nothing.
- `skipped` and `known-divergence` require a non-empty `reason`, shown in every report.
- Case and case-file keys are strict; options that a comparator would ignore are rejected
  (`path` on `exact`/`json-subset` until Phase 4 implements it, `mask` on `ids`, `tolerance` outside
  `tolerance`).
- Python 3.12 harness; Python and Node are the only workers with local end-to-end evidence.

## Phase 1 tasks (done)

| # | Task | Files | Status |
|---|---|---|---|
| 1.1 | Strict type equality and missing-path divergence in comparators | `compare.py`, `tests/test_compare.py` | done |
| 1.2 | Strict case validation, `reason` for skip/waiver | `cases.py`, `fingerprint.py`, `tests/test_cases.py`, `tests/test_fingerprint.py` | done |
| 1.3 | Cases version gate, zero-executed guard, mutant baseline, reason in reports | `api.py`, `gate.py`, `mutant.py`, `report.py`, `cli.py`, related tests | done |
| 1.4 | Verify and independent review; review findings fixed (`run()`/`check_mutant()` take a `CaseFile` only, `expected` rejected with `none`, unhashable values, empty `path`, mutant version mismatch exit 3) | — | done |
| 1.5 | Update tasks, traceability, evidence, comparators doc; commit | docs | done |

State after Phase 1 (2026-11-29): 154 tests pass, `parity selftest` 7/7, example `run` and `mutant`
exit 0 on Windows. Library API change: `run(config, case_file, workers)` and
`check_mutant(config, case_file, workers)` require a `CaseFile` (T-069 docs must use this shape).

## Later phases

2. Supervisor and robustness — done (see Phase 2 above).
3. First CI run — done: run 46556566631 (2026-12-01) green on ubuntu-latest and windows-latest; no fix needed.
4. Spec alignment per the decisions above; traceability with no unproven `done`.
5. Property tests, mutation score ≥ 80%, 100 repeated runs, PyPI.
