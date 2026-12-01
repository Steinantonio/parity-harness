# Active work — Phase 4: align the implementation with SPEC-001

## Objective

Phases 1-3 are done (false greens 73f6111, supervisor 61a7496, first green CI run 46556566631 on
Linux and Windows). Phase 4 closes every gap between SPEC-001/constitution/ADRs and the code, using
the owner decisions of 2026-11-29, so traceability has no unproven `done`. Then Phase 5 (property
tests, mutation score, 100 repeated runs, PyPI). Agents never push; the owner does.

## Phase 4 decisions (2026-11-30)

Owner-approved 2026-11-29:
- Trust boundary (constitution art. 10, Q-07, I-07): `run`, `gate` and `mutant` always print each
  worker id and its command (and cwd) before spawning anything. With an interactive terminal they
  ask `Run these N worker command(s)? [y/N]`; without one they refuse with `E_CONFIG` (exit 2)
  unless `--yes` is passed. A declined prompt is exit 2. `selftest` is exempt (it runs
  harness-generated fixtures only). The library API does not prompt.
- Error-code comparison (ADR-0003 rule 5): a case with `compare: exact` and `path: error.code`
  expects a typed worker error (`ok: false`); its `error.code` is compared and `error.message` is
  never compared. A worker that answers `ok: true` for such a case diverges. For any other case,
  `ok: false` stays `E_WORKER` (exit 2). `path` becomes valid on `exact` in general.
- `report.formats` and `report.output` in `parity.yaml` are honoured when `--report` /
  `--output-dir` are not given (`output` resolves relative to the config file).
- `gate.failOn` and the `gate` key are removed from the config schema (an unknown key, exit 2);
  `--lenient-stdout` is removed from the spec: stdout is protocol-only, no escape hatch.

Orchestrator choices (small, reversible; stated to the owner):
- AC-001-03: fail-fast stops after the current case has run on every worker, so the report names
  every worker that diverged on that case.
- SARIF keeps the error taxonomy as `ruleId` and adds a physical location: the cases file and the
  line of the case `id`, plus the worker as a logical location (ADR-0004 point 6 amended).
- `--max-payload` (bytes, default 16 MiB) on `run`, `gate`, `mutant`.
- `parity explain` prints the comparator's blind spot; `parity doctor --config` also validates the
  config and cases files and checks that each worker executable resolves (without spawning it);
  the console-encoding line reports the encoding before the harness forced UTF-8.
- AC-001-10: CI uploads the JSON report from each OS and a job diffs them byte-for-byte.
- Deferred, not V1: `--quiet`, `--no-color`, `--timestamp`, `--strict` (T-066 narrowed to `--yes`
  and `--output-dir`); a persistent trust store for "new" workers.

## Phase 4 tasks

| # | Task | Files | Status |
|---|---|---|---|
| 4.1 | Trust boundary (`--yes`, printed commands, prompt) and cross-OS report diff in CI | `cli.py`, `scripts/bootstrap_demo.py`, `scaffold.py` (README text), `.github/workflows/ci.yml`, `tests/test_cli.py`, `tests/test_scaffold.py` | done (cross-OS CI job not yet run) |
| 4.2 | Error-code comparison, `path` on `exact`, case line numbers, fail-fast completes the case | `errors.py`, `supervisor.py`, `api.py`, `cases.py`, `compare.py`, `fingerprint.py`, related tests | done |
| 4.3 | `report.*` honoured, `gate` removed, SARIF locations, `--max-payload`, `explain` blind spot, `doctor --config` | `config.py`, `cli.py`, `report.py`, `explain.py`, `scaffold.py`, `examples/tokenizer/parity.yaml`, related tests | done |
| 4.4 | Verify (local + probes); independent review | — | done (local and probes; the review is not recorded in these docs) |
| 4.5 | Spec, constitution consequence, ADR amendments, comparators, README, evidence, traceability; commit | docs | done (docs; commit by orchestrator) |

State after Phase 4 (2026-11-30), Windows 10.0.19045, Python 3.12.10:

- `python -m pytest -q -o addopts=` → `311 passed in 17.05s`.
- `parity selftest` → `selftest: 7/7 fixtures behaved as expected`.
- `scripts/demo.ps1` → exit 0 (the demo passes `--yes`).
- Probes: `parity run` without a terminal and without `--yes` → exit 2 (`E_CONFIG`), printing each worker command, cwd
  and resolved executable; error-code case (`path: error.code`) → exit 0 / 1 / 1 for code match / wrong code / `ok: true`;
  fail-fast names both diverging workers on one case; `gate.failOn` → exit 2 (unknown key); SARIF result with physical
  and logical location; `doctor --config` → exit 0.
- Independent review (orchestrator-run): 3 major (approval list hid worker `env` and the resolved executable;
  `report.output` overrode `--report`; error case answered `ok: true` recorded `actual=None`) and 8 minor findings,
  all fixed with tests before this state was recorded.
- Open question for the owner: `specs/README.md` says a behaviour change after approval is a new spec, not an
  edit; Phase 4 amended SPEC-001 in place (change log + ADR amendments) because the owner approved the
  decisions on 2026-11-29 and SPEC-001 is not yet `implemented`.
- Verified in GitHub Actions run 46767512008 (2026-12-01, commit bdb727c): 311 tests on ubuntu-latest and windows-latest, selftest 7/7, demo green on both, the
  executable resolver finds `.venv/bin/python` and the hosted `node` on Linux, and the `cross-os-report` job
  confirms the two JSON reports are byte-identical. Not verified: the Windows `taskkill` fallback.

# Phase 2 (done) — supervisor and robustness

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
  (`path` on `json-subset` and `none` is rejected; `path` on `exact` is accepted from Phase 4; `mask` on `ids`,
  `tolerance` outside `tolerance`).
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
3. First CI run — done: run 46556566631 (2026-11-30) green on ubuntu-latest and windows-latest; no fix needed.
4. Spec alignment per the decisions above; traceability with no unproven `done` — done (2026-11-30); the cross-OS CI run is pending the owner's push (see "State after Phase 4").
5. Property tests, mutation score ≥ 80%, 100 repeated runs, PyPI.
