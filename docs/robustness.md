# Robustness — the V1 trust contract

- **Status:** draft
- **Owner:** architect
- **Audience:** maintainers, early adopters, reviewers
- **Last updated:** 2026-11-22

> Trust is the product. A single false positive in the first public demo costs more than ten missing
> features.

## 1. What “robust V1” means

- **Narrow and boring.** Few commands, few comparators, no cloud, no account, no key.
- **Small surface, strong guarantees.** “Small” is the API; the engineering budget is spent on determinism,
  error handling and self-proof.
- **Hybrid.** A pure core library, a CLI adapter, and a worker protocol for cross-language execution.
- **Fail closed.** Any ambiguity — bad config, bad protocol, timeout, missing version — is an error, never a
  silent pass.
- **Provable.** The harness has its own self-test, mutation score and cross-platform matrix.

## 2. The 11 invariants

These are not features. They are conditions the CLI must never violate.

| # | Invariant | Why | Test |
|---|---|---|---|
| I-01 | Never report a divergence without case id, field and both values | The user must reproduce it | golden fixture |
| I-02 | Never report a match if a worker errored, timed out or omitted a case | False negative | `selftest` |
| I-03 | Never run a case before the version gate passes | Wrong diagnosis | `version-mismatch` |
| I-04 | Same input → same report, same order | Reproducibility | two runs + diff |
| I-05 | Never hide a skip or waiver; label it | Trust | report status |
| I-06 | Never require network, account or key | Onboarding and security | offline CI |
| I-07 | Never run a worker without printing the command (or `--yes`) | Security | `tests/test_cli.py::test_no_yes_and_no_tty_refuses_without_starting_workers`, `test_yes_prints_commands_to_stderr_and_keeps_stdout_json`, `test_interactive_decline_exits_two`, `test_approval_list_shows_executable_and_sorted_env` (2026-11-30) |
| I-08 | Never treat a harness bug as a divergence | Diagnosis | exit `4` vs `1` |
| I-09 | Never compare floats without explicit tolerance or ordering | False positive | property test |
| I-10 | Never merge a comparator without a mutant test | False green | mutation score |
| I-11 | Never patch a worker's own I/O encoding; test it instead | False green on one OS | `tests/test_supervisor.py::test_worker_env_is_inherited_plus_overrides`, `test_naive_worker_fails_unicode_when_env_is_not_forced`; selftest `worker-encoding-not-forced` (2026-12-10) |

## 3. The robustness stack

```
┌──────────────────────────────────────────────┐
│ 6. Integration: JUnit/SARIF, non-interactive  │
├──────────────────────────────────────────────┤
│ 5. Self-proof: selftest, mutation, no flaky   │
├──────────────────────────────────────────────┤
│ 4. Taxonomy: 0/1/2/3/4, matched/diverged/waived│
├──────────────────────────────────────────────┤
│ 3. Supervision: timeout, kill tree, protocol  │
├──────────────────────────────────────────────┤
│ 2. Comparison: mask, subset, tolerance        │
├──────────────────────────────────────────────┤
│ 1. Determinism: clock/network/random = zero   │
└──────────────────────────────────────────────┘
```

Each layer depends on the one below. A beautiful SARIF report is worthless if the report changes between
two runs.

## 4. Pillar comparison

| Pillar | Original promise | New pressure | Verdict | Concrete adjustment |
|---|---|---|---|---|
| CLI small, MIT, language-agnostic, external contract | portability and audit | hybrid, pipeline, security | **Reframe** | “small surface, strong guarantees”; core library + CLI; trust boundary |
| Hand-derived expectations by default | non-circularity | library API, LLM cases | **Strengthen** | `source` required; `reviewedBy`; API default hand |
| Comparator registry | explicit claim | false positives/negatives | **Strengthen** | `mask`, `explain`, property-based, mutant per comparator |
| Version gate | correct diagnosis | pipeline | **Strengthen** | gate before any case; exit `3`; version in report |
| Mutant | anti-false-green | self-proof | **Expand** | `selftest` + mutation score; mutant in CI |
| Five-minute path | adoption | pipeline-first, library | **Reframe** | 5 min local + CI snippet + library example |
| **New: Pipeline contract** | — | exit codes, JUnit/SARIF, no prompt | **Add** | `0/1/2/3/4`; `--yes` (replaces `--non-interactive`); `--output-dir` |
| **New: Self-proof** | — | trust | **Add** | `parity selftest`; mutation ≥ 80%; zero flaky |
| **New: Hybrid API** | — | library | **Add** | `run()` returns `Report`; CLI is an adapter |
| **New: Trust boundary** | — | security | **Add** | print command; `--yes`; no auto-run in fork PRs |

## 5. CLI surface

| Command | Role | Robustness built in |
|---|---|---|
| `parity init` | scaffold | template runs on the first try |
| `parity run` | execute | fail fast (the current case finishes on every worker), `--all`, `--report`, `--output-dir`, `--yes`, `--max-payload`; trust prompt or refusal before any spawn |
| `parity gate` | version | exit `3` before cases; `--yes`, `--max-payload` |
| `parity mutant` | anti-false-green | declared, reproducible mutation (`--case`, `--worker`, `--mutation`); `--yes`, `--max-payload` |
| `parity doctor` | environment | UTF-8 (console-encoding line), runtimes, PyYAML; `--config` also validates config, cases and that each worker executable resolves, without spawning it |
| `parity selftest` | self-proof | pass/fail/mutant/timeout/protocol/version fixtures; exempt from the trust prompt |
| `parity explain` | diagnosis | comparator and blind spot (`--config`) |

Flags in the parser (2026-11-30): `--config`, `--all`, `--report` (repeatable), `--output-dir`, `--yes`,
`--max-payload`, `--case`, `--worker`, `--mutation`, `--version`. `--timeout` is not a flag: timeouts are set per
worker in `parity.yaml`. Deferred, not V1 (T-066): `--non-interactive`, `--no-color`, `--quiet`, `--strict`,
`--timestamp`. Without an interactive terminal, `run`, `gate` and `mutant` refuse without `--yes`, which covers
the CI case that `--non-interactive` was meant for.

## 6. Error taxonomy and exit codes

| Code | Exit | Meaning | Example |
|---|---|---|---|
| `E_CONFIG` | `2` | config or case is invalid | unknown comparator, unknown key |
| `E_PROTOCOL` | `2` | worker violated the protocol | bad JSON, wrong id, out-of-order |
| `E_WORKER` | `2` | worker failed to start, crashed or timed out | timeout, non-zero exit |
| `E_VERSION` | `3` | `contractVersion` mismatch | config 2, worker 1 |
| `E_DIVERGENCE` | `1` | outputs differ | `total` 104.90 vs 104.92 |
| `E_INTERNAL` | `4` | harness bug | unexpected exception |

The distinction between `1`, `2` and `4` is the difference between “your code differs”, “your setup is
wrong” and “the harness is wrong”. Collapsing them is how trust is lost.

## 7. Self-proof policy

- **`parity selftest`** runs known-pass, known-fail, mutant, timeout, bad-JSON, out-of-order,
  version-mismatch and worker-encoding-not-forced fixtures; it is part of CI, not optional.
- **Mutation score** for the comparator core is ≥ 80%; below that, the PR does not merge.
- **No flaky tests.** A test that fails intermittently is fixed or removed, never retried into green.
- **Cross-platform.** The same suite produces the same report on Windows and Linux, twice in a row.
- **Repeated runs.** Two identical runs must produce byte-identical JSON (no timestamp by default).

## 8. Priority matrix

| Item | Trust impact | Effort | Priority |
|---|---|---|---|
| Self-test fixtures | High | Low | **P0** |
| Error taxonomy + exit codes | High | Low | **P0** |
| Deterministic report | High | Low | **P0** |
| Timeout + kill tree | High | Medium | **P0** |
| Strict config/case validation | High | Medium | **P0** |
| Comparators + `mask` + `explain` | High | Medium | **P0/P1** |
| JUnit + SARIF | High (pipeline) | Medium | **P1** |
| Mutation score | High | Medium | **P1** |
| Library API | Medium | Medium | **P1** |
| Parallelism | Medium | High | **P2** |
| Plugin API | Low | High | **P2** |
| HTTP/MCP | Low for V1 | High | **P2** |

## 9. The V1 cut

**In V1**

- Core library + CLI adapter.
- `init`, `run`, `gate`, `mutant`, `doctor`, `selftest`, `explain`.
- Workers over stdio.
- Comparators: `ids`, `exact`, `json-subset`, `tolerance`; `mask` for volatile fields.
- Reports: text, JSON, JUnit, SARIF.
- Exit codes `0/1/2/3/4`; error taxonomy.
- Timeout, kill tree, strict validation, deterministic report, hashes and versions.
- Windows and Linux.
- Library API: `run()` returns `Report`.
- Self-test, mutation score ≥ 80%, zero flaky.

**Out of V1**

- `unordered-set` / `multiset`.
- HTTP and MCP transports.
- Plugin API.
- `parity record`.
- Parallel execution.
- Native CI annotations and a GitHub Action.
- macOS.
- UI, dashboard, hosted service.
- Contract registry.

## 10. Waves

The detailed plan is in [`docs/waves.md`](waves.md).

| Wave | Name | Scope | Exit |
|---|---|---|---|
| 0 | Documentation | brief, spec, ADRs, research, robustness, waves | SPEC-001 approved |
| 1 | Trust foundation | core, validation, supervisor, errors, report, doctor, selftest | two runs identical; timeout does not hang |
| 2 | Comparison | 4 comparators, mask, explain, property tests, mutant | mutation ≥ 80% |
| 3 | Pipeline | JUnit/SARIF, non-interactive, exit codes, CI | a PR fails correctly |
| 4 | Hybrid + onboarding | library API, init, demo, PyPI | 5-minute demo; 10-line API |
| 5 | Launch | article, issues, feedback loop | 3 external contracts or 5 real-case issues |
| 6 | Later | transports, plugin, record, parallel | demand-driven |

## 11. Next steps

1. Freeze the 11 invariants as acceptance criteria before code.
2. Define the error taxonomy and exit codes, with one test per code.
3. Build the `selftest` fixture repository.
4. Implement the supervisor: timeout, kill tree, stderr tail, max payload.
5. Implement strict validation: unknown key, unknown comparator, missing `expected`.
6. Implement the four comparators, `mask` and `explain`, each with a mutant fixture.
7. Implement the deterministic report with contract/case hashes and worker versions.
8. Implement JUnit/SARIF and the `--yes` trust boundary (replaces `--non-interactive`), validated in CI.
9. Expose the library API (`run()` → `Report`) and make the CLI use it.
10. Add mutation score, zero-flaky and Windows/Linux matrix to CI.

## 12. Related documents

- [`docs/waves.md`](waves.md) — wave-by-wave delivery plan.
- [`docs/comparators.md`](comparators.md) — comparator semantics and blind spots.
- [`docs/risks.md`](risks.md) — R-01, R-18, R-19, R-20, R-21.
- [`docs/adr/0004-report-format-and-ci-gate.md`](adr/0004-report-format-and-ci-gate.md) — reports and exit codes.
- [`specs/001-harness-core/spec.md`](../specs/001-harness-core/spec.md) — acceptance criteria.
