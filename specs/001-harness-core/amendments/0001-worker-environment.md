# Amendment 0001 — Worker environment fidelity

- **Status:** Approved (owner, 2026-12-09) — W1 closed; implementation may start at E-02
- **Date:** 2026-12-09
- **Base spec:** `specs/001-harness-core/spec.md` (approved)
- **ADR:** `docs/adr/0005-worker-environment-fidelity.md`
- **Trigger:** a real defect in a production voice pipeline (Node writes UTF-8, Python worker reads cp1252),
  reproduced against this harness with `exit 0`

## 1. The problem in one sentence

`supervisor.py:319-320` sets `PYTHONUTF8` and `PYTHONIOENCODING` for every worker, so a worker that decodes its
own stdio with the platform default passes on Windows instead of failing.

## 2. Spec delta (proposed replacement text)

> ### AC-001-10 (amended) — UTF-8 is a wire guarantee; the worker owns its own encoding
>
> - **Given** a case with `Ação`, `straße`, Turkish `I/ı`, an emoji and CRLF line endings
> - **When** the suite runs on Windows and Linux
> - **Then** token lists and reports are identical
> - **And** the harness writes UTF-8 bytes and decodes worker stdout as strict UTF-8, reporting invalid bytes
>   as `E_PROTOCOL`
> - **And** the harness never adds a runtime-specific variable (such as `PYTHONUTF8` or `PYTHONIOENCODING`)
>   to a worker environment; the worker gets the harness environment plus the `env` overrides declared in
>   `parity.yaml`, and nothing else
> - **And** a worker that decodes its stdio with the platform default *fails* a non-ASCII case instead of
>   passing because the harness set the encoding for it (negative control)
>
> ### AC-001-10b (new) — the environment a worker will see is inspectable
>
> - **Given** `parity doctor --config parity.yaml`
> - **When** the operator's environment already exports `PYTHONUTF8` or `PYTHONIOENCODING`
> - **Then** doctor reports it as inherited information, without failing
> - **And** `parity run` still prints every declared override before spawning.

The invariant list grows with the same change: `specs/001-harness-core/spec.md:215` says 11 invariants instead
of 10, and `docs/robustness.md` gains I-11, *a worker's own I/O encoding is tested, never patched*. The living
references follow: the README docs index, robustness §11, the open timestamp checklist in `tasks.md`, and the
`7/7` selftest count in `docs/release-checklist.md` (now `8/8`).

`docs/research/0002-environment-matrix.md:68` ("Force UTF-8 on both sides") is reworded to: *UTF-8 on the wire
in both directions; the worker's own decoding is its responsibility and is covered by a negative control.*

## 3. Test plan — red first

| # | Test | Where | Asserts |
|---|---|---|---|
| T1 | `test_worker_env_is_inherited_plus_overrides` | `tests/test_supervisor.py` | A worker that echoes `os.environ` sees `PYTHONUTF8`/`PYTHONIOENCODING` only when the harness process had them; a `WorkerConfig.env` override wins over an inherited value |
| T2 | `test_naive_worker_fails_unicode_when_env_is_not_forced` | `tests/test_supervisor.py` | `tests/fixtures/naive_encoding_worker.py` (no `reconfigure`) launched with `env={"PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}` does **not** return `["ação","crédito"]`; the failure is a divergence or `E_PROTOCOL`, never `OK` |
| T3 | `test_doctor_reports_inherited_encoding_vars` | `tests/test_cli.py` | The doctor line is informational; exit code stays `0` |
| T4 | selftest fixture `worker-encoding-not-forced` | `src/parity_harness/selftest.py` | Runs a generated naive worker and expects **failure**; a green result is a harness bug (exit 4) |
| T5 | `test_example_worker_still_passes_after_removing_injection` | `tests/test_supervisor.py` | The shipped example worker keeps its own `reconfigure` and stays green with no injected env |

T2 and T4 must force the broken environment through config, not through the ambient shell: on Linux the locale
is already UTF-8, so an ambient-only negative control would silently test nothing. `scripts/demo.ps1:37-38`
and `scripts/demo.sh:23-24` export the variables for the harness process, and workers inherit them; the
fixtures must therefore declare `env` explicitly.

**Observed red at E-03…E-07 (2026-12-09):** T1 and T3 fail before E-08; T2 and T4 pass, because an explicit
`env` override already wins over `setdefault`, and forcing the environment through config is exactly what makes
them deterministic on both OSes. T1 is the test that observes the injection; T2/T4 are the deterministic
regression controls that keep it from coming back through the config path. Detail and output:
`docs/evidence/AC-001-10.md`.

## 4. Implementation plan in waves

### W1 — Documentation and approval (no code)

- ADR 0005 accepted by the owner; this amendment approved.
- `docs/risks.md` R-11 mitigation changes from "Force UTF-8" to "prove the worker sets it itself; negative
  control in CI".
- Exit: owner approval recorded in the ADR status line.

### W2 — Red tests and fixtures

- Add `tests/fixtures/naive_encoding_worker.py` (a copy of the example worker without lines 53-54).
- Write T1–T5; run them and capture the expected failures (T1, T2, T4 fail; T3, T5 pass).
- Exit: red for the right reason, captured in `docs/evidence/`.

### W3 — Minimal implementation

- Delete `supervisor.py:319-320`.
- Add the doctor informational line (inherited encoding variables) — `src/parity_harness/cli.py`.
- CHANGELOG entry + migration note in the README: a Python worker must call
  `sys.stdin.reconfigure(encoding="utf-8")` and `sys.stdout.reconfigure(encoding="utf-8")`, the same two lines
  the scaffolds already generate (`scaffold.py:153-154`, `selftest.py:70-71`).
- Exit: T1–T5 green locally on Windows and Linux.

### W4 — Evidence and closure

- `docs/evidence/AC-001-10.md`: new section with the before/after table (exit `0` vs `E_PROTOCOL`) and the
  negative-control output.
- `docs/traceability.md`: map the amended AC.
- `docs/robustness.md`: add an invariant "a worker's own I/O encoding is tested, never patched".
- CI: the `windows-latest` job is the one that proves it; leave the `posix` job unchanged and confirm the
  negative control is deterministic on both through the declared `env`.
- Exit: full `pytest`, `parity selftest`, the demo and the mutation gate green on both OSes.

## 5. Task list

| # | Task | Files | Status |
|---|---|---|---|
| E-01 | Accept ADR 0005 / this amendment | `docs/adr/0005-*.md` | **done** 2026-12-09 |
| E-02 | Add naive-encoding fixture worker | `tests/fixtures/naive_encoding_worker.py` | **done** 2026-12-09 |
| E-03 | T1 env inheritance + override precedence | `tests/test_supervisor.py` | **done** 2026-12-09 (red) |
| E-04 | T2 broken worker fails on a non-ASCII case | `tests/test_supervisor.py` | **done** 2026-12-09 |
| E-05 | T3 doctor informational line | `tests/test_cli.py`, `src/parity_harness/cli.py` | **done** 2026-12-10 |
| E-06 | T4 selftest fixture expecting failure | `src/parity_harness/selftest.py` | **done** 2026-12-09 |
| E-07 | T5 example worker green with no injection | `tests/test_supervisor.py` | **done** 2026-12-09 |
| E-08 | Remove the two `setdefault` calls | `src/parity_harness/supervisor.py:319-320` | **done** 2026-12-10 |
| E-09 | CHANGELOG + README migration note | `README.md`, `CHANGELOG.md` | **done** 2026-12-10 |
| E-10 | Risks/traceability/robustness updates | `docs/*.md` | **done** 2026-12-10 |
| E-11 | Evidence section with real command output | `docs/evidence/AC-001-10.md` | **done** 2026-12-10 |
| E-12 | Full suite + demo on Windows and Linux | CI | partial 2026-12-10 — Windows local green (445 passed, selftest 8/8, demo exit 0); Linux waits for the owner's push |

## 6. Blast radius and rollback

- **Affected:** only workers that depend on the injected variables, i.e. Python workers that never set their
  own encoding. The shipped example, every scaffolded worker and every selftest fixture already set it. This
  includes third-party Python workers built against 0.1.0: they must add the two `reconfigure` lines (owner
  decision of 2026-12-09).
- **Not affected:** the NDJSON protocol, request ids and ordering, comparators, `mask`, report formats, exit
  codes, config schema and fingerprints.
- **Changes together, because it shares the supervisor:** `run`, `gate`, `mutant` and the library `run()`.
- **Not in scope:** the harness's own stdout/stderr forcing (`cli.py:48`); that is the harness's output, not the
  worker's.
- **Rollback:** restore the two lines; the suite returns to its previous state. No data or contract migration.
- **Cost estimate:** two-line core change, one CLI line, one fixture, five tests, four docs. Half a day, one
  commit per wave.

## 7. Owner decisions (2026-12-09)

| # | Question | Decision |
|---|---|---|
| 1 | Should `parity doctor` *fail* when the operator's locale is not UTF-8? | **No.** Informational line; the worker may set its own encoding and a hard failure blocks a legitimate setup |
| 2 | Breaking change now in 0.1.x, or wait for 0.2? | **Now**, in 0.1.x — no external worker to migrate yet, and retracting a claim later costs more |
| 3 | Is the blast radius acceptable, including third-party workers? | **Yes**, confirmed. The two `reconfigure` lines (or `python -X utf8`) are the migration |

4. If a future CI matrix includes a cp1252-locale runner, keep the config-forced negative control anyway: it is
   deterministic and does not depend on the runner image.
