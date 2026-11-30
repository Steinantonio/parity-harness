# Active work — Phase 1: remove false greens

## Objective

Make every reproduced false green fail closed, with a regression test per case, before the
supervisor hardening (Phase 2), the first Linux CI run (Phase 3), spec alignment (Phase 4) and the
v0.1 close-out (Phase 5, including T-068, the 100-run check). Do not push to a remote.

## Decisions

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

## Phase 1 tasks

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

2. Supervisor: kill tree on both OSes, isolate a failed worker under `--all`, payload limit,
   catch-all exit 4, describe/error type validation, sanitize JUnit/JSON. Also: `config.py`
   `cases.defaultCompare` with a non-string value still raises `TypeError` (traceback, exit 1);
   `contract.version: abc` likewise.
3. Owner pushes; fix what Linux CI reports.
4. Spec alignment per the decisions above; traceability with no unproven `done`.
5. Property tests, mutation score ≥ 80%, 100 repeated runs, PyPI.
