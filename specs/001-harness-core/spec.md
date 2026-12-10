# SPEC-001 — Harness core

- **Status:** approved
- **Owner:** architect
- **Requirements:** R-01…R-09, R-12, R-17…R-22
- **ADRs:** 0001, 0002, 0003, 0004
- **Contract impact:** defines the v0.1 config schema, worker protocol, case schema and exit codes
- **Last updated:** 2026-11-30 (Phase 4 amendments, see §9)

## 1. Problem

There is no small, language-agnostic tool that takes a contract, a set of cases and two or more independent
implementations, and proves they agree. The reference demo proves the pattern for one RAG contract, but its
runner is hardcoded to two CLIs, `docId` and `k`.

This spec defines the smallest harness that is useful to a stranger: one config file, one worker protocol,
four comparators, four report formats, a version gate, a mutant mode and a library API.

## 2. Scope

**In scope (v0.1)**

- `parity init` — scaffold a contract, two workers and three cases.
- `parity doctor` — check the environment, worker commands, encoding and config.
- `parity run` — execute cases against every worker and compare.
- `parity gate` — verify `contractVersion` agreement before running.
- `parity mutant` — prove the suite can fail.
- `parity selftest` — run known-pass, known-fail, mutant, timeout, protocol and version fixtures.
- `parity explain <case>` — show the case, the comparator and the blind spot.
- Config: `parity.yaml`; cases: `cases.json`.
- Worker protocol: NDJSON over stdio; `describe` and `run`.
- Comparators: `ids`, `exact`, `json-subset`, `tolerance`; `mask` for volatile fields.
- Reports: text (default), JSON, JUnit XML, SARIF; deterministic by default.
- Exit codes: 0 match, 1 divergence, 2 config/worker/protocol error, 3 version mismatch, 4 internal harness
  error.
- Library API: `run()` returns a `Report`; the CLI is an adapter over the same core.
- Windows and Linux; UTF-8 forced on worker stdio.

**Out of scope (v0.1)**

- HTTP and MCP transports (SPEC-002).
- GitHub Action and native CI annotations (SPEC-002).
- Plugin API for third-party comparators/reporters (SPEC-003).
- Case generation from a reference implementation (SPEC-003; `parity record`).
- `unordered-set` / `multiset` (SPEC-002).
- Parallel execution, sharding, retries.
- A UI, dashboard or hosted service.
- Performance benchmarking.

## 3. Glossary

See [`docs/glossary.md`](../../docs/glossary.md). Key terms: **contract**, **worker**, **case**,
**comparator**, **expectation**, **mutant**, **gate**.

## 4. User stories

| ID | Story |
|---|---|
| US-001-01 | As a maintainer of two SDKs, I want one command that runs the same cases against both, so that I stop maintaining two test suites. |
| US-001-02 | As a reviewer, I want a report that names the first diverging case and field, so that I can reproduce it without reading the harness. |
| US-001-03 | As a platform engineer, I want a version gate that fails before any case runs, so that a half-applied contract change cannot masquerade as a ranking regression. |
| US-001-04 | As a skeptic, I want to mutate one worker and watch the suite fail, so that I believe the green build means something. |
| US-001-05 | As an OSS maintainer, I want to add a third worker in a language the harness does not import, so that contributors can use their own toolchain. |
| US-001-06 | As a CI owner, I want a JUnit or SARIF report, so that failures appear where my team already looks. |
| US-001-07 | As a newcomer, I want a five-minute demo with no keys, so that I can decide whether this is worth adopting. |

## 5. Acceptance criteria

### AC-001-01 — Init scaffolds a runnable project

- **Given** an empty directory
- **When** `parity init` runs
- **Then** it creates `parity.yaml`, `cases.json`, `workers/python/worker.py`, `workers/node/worker.mjs`
  and a `README.md` with the next command
- **And** `parity run` in that directory exits `0` with at least three cases and two workers.

### AC-001-02 — Same cases, every worker, same order

- **Given** three workers and ten cases
- **When** `parity run` executes
- **Then** every worker receives the ten cases in file order
- **And** the report contains thirty comparisons.

### AC-001-03 — A divergence names the case and the field

- **Given** two workers that disagree on case `tokenize-unicode`
- **When** `parity run` executes
- **Then** the exit code is `1`
- **And** the report names the case id, both worker ids, the field and both values
- **And** by default the run stops at the first divergence; `--all` runs every case and aggregates.
- **And** (amended 2026-11-30) the current case finishes on every worker before the run stops, so the report
  names every worker that diverged on that case.

### AC-001-04 — Version gate runs before cases

- **Given** `contractVersion: 2` in `parity.yaml` and a worker that declares `1`
- **When** `parity run` or `parity gate` executes
- **Then** the exit code is `3`
- **And** no case is executed
- **And** the report names the config version and the worker version.

### AC-001-05 — Comparators are explicit and validated

- **Given** cases using `ids`, `exact`, `json-subset` and `tolerance`, plus `mask` for volatile fields
- **When** `parity run` executes
- **Then** each comparator behaves as documented in `docs/comparators.md`
- **And** an unknown comparator is a config error (exit `2`), never a silent pass.
- **And** (amended 2026-11-30) `path` is accepted on `exact` as well as on `ids` and `tolerance`; `mask` applies
  to the value that `path` extracts.
- **And** (amended 2026-11-30) a case with `compare: exact` and `path: error.code` expects a typed worker
  error; see AC-001-15.

### AC-001-06 — Reports are consumable

- **Given** a run with one divergence
- **When** the user passes `--report json`, `--report junit` or `--report sarif`
- **Then** each output validates against its consumer (JSON parse, JUnit schema, SARIF schema)
- **And** the text report remains the default.

### AC-001-07 — Mutant proves the suite can fail

- **Given** a green suite
- **When** `parity mutant --case tokenize-unicode --mutation lower-vs-invariant` executes
- **Then** the harness runs a mutated worker (or mutates the comparison) and exits `0` only if the suite
  reports a failure
- **And** if the suite still passes, it exits `1` with `harness did not detect the mutation`.

### AC-001-08 — Timeout and crash do not hang

- **Given** a worker that sleeps beyond `timeout` or exits non-zero
- **When** `parity run` executes
- **Then** the harness kills the process tree within one second of the timeout
- **And** reports `worker-error` with the worker id and the last 20 lines of stderr
- **And** the command returns within `timeout + 2s`.

### AC-001-09 — The comparison core is deterministic

- **Given** the same config, cases and worker outputs
- **When** `parity run` executes twice
- **Then** the JSON report is byte-identical, except for fields explicitly documented as volatile
- **And** the report contains no wall-clock timestamp by default.

### AC-001-10 — UTF-8 and locale are explicit

- **Given** a case with `Ação`, `straße`, Turkish `I/ı`, an emoji and CRLF line endings
- **When** the suite runs on Windows and Linux
- **Then** token lists and reports are identical
- **And** the harness forces UTF-8 on worker stdio and documents the normalization rule.

### AC-001-11 — Worker protocol is request/response

- **Given** a worker that implements `describe` and `run`
- **When** the harness starts it
- **Then** `describe` returns `name`, `contractVersion` and `capabilities`
- **And** each `run` request receives exactly one response with the same `id`, in order
- **And** the harness never sends the next request before the previous response.

### AC-001-12 — Five-minute demo

- **Given** a clean clone with Python 3.12 and Node 22 installed
- **When** the user runs `.\scripts\demo.ps1` on Windows or `./scripts/demo.sh` on Linux
- **Then** the demo runs ten cases against two workers, prints a green report and exits `0` in under five
  minutes
- **And** the bootstrap creates or reuses a virtual environment and installs dependencies with explicit
  fallbacks; a configured wheelhouse may be used for offline installation
- **And** only dependency bootstrap may access the configured package index; the harness, workers and demo
  commands use no network service and require no secret.

### AC-001-13 — Selftest proves the harness

- **Given** a clean checkout
- **When** `parity selftest` runs
- **Then** it executes known-pass, known-fail, mutant, timeout, bad-JSON, out-of-order and version-mismatch
  fixtures
- **And** exits `0` only if every fixture produces the expected outcome
- **And** the output names any fixture that did not behave as expected.

### AC-001-14 — Library and CLI agree

- **Given** the same contract, cases and worker outputs
- **When** the library `run()` and the CLI `parity run` execute
- **Then** both produce the same `Report` — same comparisons, same order, same exit code
- **And** the CLI contains no comparison logic of its own.

### AC-001-15 — Error taxonomy is explicit

- **Given** a config error, a protocol violation, a worker timeout, a version mismatch and an internal
  harness bug
- **When** each is triggered
- **Then** the exit codes are `2`, `2`, `2`, `3` and `4` respectively
- **And** the report names the error code and the case/worker where applicable.
- **And** (amended 2026-11-30) for a case with `compare: exact` and `path: error.code`, a worker reply with
  `ok: false` is compared by `error.code` only; a reply with `ok: true` diverges. For any other case an
  `ok: false` reply is a worker error (exit `2`).

## 6. Rules and invariants

- The harness never imports, links or reads the internals of a worker. The worker protocol is the only
  integration surface.
- Workers start in config order; cases run in file order.
- A worker's stdout is protocol-only. Logs go to stderr. There is no escape hatch: `--lenient-stdout` was
  removed from V1 (amended 2026-11-30).
- Running a worker is a trust boundary (constitution art. 10). `run`, `gate` and `mutant` print each worker id,
  command, cwd and resolved executable before spawning anything. Without an interactive terminal they refuse
  (`E_CONFIG`, exit `2`) unless `--yes` is given; an interactive decline is exit `2`. `selftest` and the library
  API are exempt (amended 2026-11-30).
- The comparison core is pure: no clock, no network, no environment reads.
- Every comparator has a documented blind spot in `docs/comparators.md`.
- A case requires `expected` unless `compare: none` (used for error-only cases).
- Errors compare codes, not human messages. A message change is not a divergence. An error case
  (`compare: exact`, `path: error.code`) never compares `error.message` (amended 2026-11-30).
- A `reference` or `llm` expectation (generated from an implementation or proposed by a model) is labeled,
  requires `reviewedBy`, and is never the default.
- A green run is only valid if the mutant suite has been run at least once for the comparators in use.
- The 11 invariants in `docs/robustness.md` are part of this spec, not advice. I-11 (a worker's own I/O
  encoding is tested, never patched) comes from `specs/001-harness-core/amendments/0001-worker-environment.md`.
- Exit `4` is reserved for internal harness errors; it is never used for a user divergence.
- The CLI and the library must produce the same report for the same inputs.
- The harness's own test suite must be deterministic. A flaky test is a bug; a retry that hides it is not a
  fix.
- `parity selftest` runs known-pass, known-fail, mutant, timeout and protocol-error fixtures; it is part of
  CI, not an optional command.
- Every comparator has a mutation fixture, and the mutation score of the comparator core is a release gate.
- The same suite must produce the same report on Windows and Linux, twice in a row.

## 7. Non-functional requirements

| Requirement | Target | How it is measured |
|---|---|---|
| Startup | < 2 s for two workers | `time parity run --case smoke` |
| Throughput | 100 cases × 3 workers < 10 s on a laptop | benchmark script, no network |
| Memory | < 200 MB for the harness process | `ps`/Task Manager on the demo |
| Portability | Windows 11 + Ubuntu 24.04 | CI matrix |
| Reliability | No flaky test; same report twice | repeated run + CI matrix |
| Self-test | Known pass/fail/mutant/timeout fixtures | `parity selftest` |
| Mutation score | ≥ 80% for the comparator core | mutation tool |
| Library API | `run()` returns a `Report` | API test |
| CLI/library parity | Same report for the same inputs | parity test |
| Dependencies | A small set of vetted dependencies, each justified in an ADR | review |
| No secrets | zero | CI job with no secrets |

## 8. Open questions

All proposed answers below were approved by the owner on 2026-11-24. They are decisions, not suggestions.
Q-02 and Q-07 were amended by the owner on 2026-11-29 (see §9).

| ID | Question | Decision | Owner | Blocks |
|---|---|---|---|---|
| Q-01 | Fail fast or aggregate by default? | Fail fast; `--all` aggregates | architect | AC-001-03 |
| Q-02 | What if a worker logs to stdout? | Protocol on stdout, logs on stderr. Amended 2026-11-29: no escape hatch; `--lenient-stdout` removed from V1 | conformance engineer | AC-001-11 |
| Q-03 | Do cases support skip/known-divergence? | `status: active\|skipped\|known-divergence` + reason | architect | AC-001-05 |
| Q-04 | How is the case schema versioned? | `schemaVersion` separate from `contractVersion` | architect | AC-001-05 |
| Q-05 | Can `unordered-set` hide duplicates? | No; use `multiset` when duplicates matter | conformance engineer | AC-001-05 |
| Q-06 | Is `parity record` in v0.1? | No; v0.2, labeled `source: reference` | architect | scope |
| Q-07 | What is the trust model for `parity.yaml`? | Print each worker's id, command, cwd and resolved executable before spawning; interactive prompt, otherwise refuse unless `--yes` (amended 2026-11-29: `--yes` is required without a terminal, not only for new workers) | architect | AC-001-08 |

## 9. Change log

| Date | Change | Reason | Approver |
|---|---|---|---|
| 2026-11-21 | Draft created | Initial documentation-first pass | pending |
| 2026-11-22 | V1 robustness cut | Add selftest, library API, mask, exit 4; move `unordered-set` out; add AC-001-13…15 | pending |
| 2026-11-24 | Approved; Q-01…Q-07 accepted | Owner decision; implementation can start | owner |
| 2026-11-25 | Clarify AC-001-12 dependency bootstrap | Owner approved package-index access for initial dependency installation; demo execution remains offline | owner |
| 2026-11-30 | Phase 4 amendments: Q-02 and Q-07 amended; `--lenient-stdout` and `gate.failOn` removed from V1; trust boundary rule; `path` on `exact`; error-case rule (AC-001-05, AC-001-15); fail-fast completes the current case (AC-001-03) | Align spec with the implementation. Owner decisions of 2026-11-29; orchestrator choices (fail-fast completion, `--max-payload` capped at 1 GiB, `report.formats`/`report.output` in config, SARIF locations, `doctor --config`, `explain` blind spot) recorded in PLAN.md "Phase 4 decisions" | owner (decisions 2026-11-29) |
