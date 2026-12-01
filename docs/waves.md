# Waves — V1 delivery plan

- **Status:** draft
- **Owner:** orchestrator
- **Last updated:** 2026-11-22

A wave ends when its exit criterion is met, not when a calendar says so. Each wave has a scope, an explicit
out-of-scope list, and evidence that proves the exit.

## Wave 0 — Documentation and spec (current)

**Objective:** approve the V1 contract before writing code.

**In scope**

- Brief, constitution, SPEC-001, plan, tasks.
- ADRs 0001–0004, research 0001–0004.
- Robustness contract and this wave plan.
- Risk register, glossary, traceability.

**Out of scope**

- Any production code, package, demo or CI pipeline.

**Exit criterion**

- SPEC-001 approved.
- Blocking questions Q-01…Q-07 closed.
- Three external reviews recorded.
- Relative links in every Markdown file resolve.

**Evidence:** `specs/README.md` status, review notes in `docs/evidence/`, link check output.

**Risks:** docs drift from the intended V1; over-documentation delays the build.

**Estimate:** 2–3 days.

## Wave 1 — Trust foundation

**Objective:** make the harness deterministic and fail-closed before it compares anything.

**In scope**

- Package skeleton and `parity` entry point.
- Core library API skeleton: `Contract`, `Case`, `Worker`, `Report`, `run()`.
- Strict config and case validation: unknown key, unknown comparator and missing `expected` fail.
- Error taxonomy and exit codes `0/1/2/3/4`.
- Worker supervisor: spawn, NDJSON, request/response order, timeout, kill tree, stderr tail.
- Deterministic report skeleton: stable order, no timestamp, contract/case hashes.
- `parity doctor`.
- `parity selftest` with pass, fail, mutant, timeout, bad-JSON, out-of-order and version-mismatch fixtures.
- Minimal comparators needed to run the self-test: `ids` and `exact`.

**Out of scope**

- `json-subset`, `tolerance`, `mask`, `explain`.
- JUnit/SARIF.
- Public library docs.
- HTTP/MCP.

**Exit criterion**

- Two identical runs produce byte-identical JSON.
- A hung worker is killed within `timeout + 1 s` and reported as `worker-error`.
- Bad JSON, out-of-order response and version mismatch produce the documented exit codes.
- `parity selftest` is green.

**Evidence:** AC-001-08, 09, 10, 11, 13; `docs/evidence/`.

**Risks:** process management on Windows; encoding; zombie processes.

**Estimate:** 5–7 days.

## Wave 2 — Comparison semantics

**Objective:** make the claim explicit and resistant to false positives and false negatives.

**In scope**

- Comparators: `ids`, `exact`, `json-subset`, `tolerance`.
- `mask` for volatile fields (timestamps, IDs, trace IDs, durations).
- `parity explain <case>`: comparator, blind spot, example.
- Property-based tests for comparators: reflexivity, subset semantics, tolerance boundaries.
- Mutant fixture per comparator.
- Negative controls: known-equal corpus passes, known-different corpus fails.

**Out of scope**

- `unordered-set` / `multiset`.
- Stream and binary comparators.
- Plugin API for comparators.

**Exit criterion**

- Mutation score for the comparator core ≥ 80%.
- The known-equal corpus has zero false positives.
- The known-different corpus has zero false negatives.
- `explain` names the comparator and its blind spot for every case.

**Evidence:** AC-001-05, 07, 14; mutation report; corpus results.

**Risks:** comparator blind spots; hand-derived cases are laborious; `json-subset` hiding extra fields.

**Estimate:** 4–6 days.

## Wave 3 — Pipeline integration

**Objective:** make the CLI usable in CI without glue.

**In scope**

- JUnit XML and SARIF reports, validated against their schemas.
- `--yes` and `--output-dir` (`--non-interactive`, `--no-color` and `--quiet` deferred; see `docs/robustness.md` §5).
- Exit code `4` for internal harness errors.
- CI matrix: Windows and Linux, Python 3.12 and Node 22.
- Repeated-run job: two runs, byte-identical JSON.
- No-flaky policy enforced in CI.

**Out of scope**

- GitHub Action wrapper.
- Native annotations for GitHub/GitLab/Azure.
- Container image.
- Parallel execution.

**Exit criterion**

- A PR with a deliberate divergence fails with the right exit code and a readable JUnit/SARIF report.
- No command prompts for input when `CI=true`.
- The same suite produces the same report on Windows and Linux, twice in a row.
- No retry is used to hide a flaky test.

**Evidence:** AC-001-06, 09, 10; CI run links.

**Risks:** SARIF schema drift; JUnit consumer differences; Windows path handling.

**Estimate:** 3–5 days.

## Wave 4 — Hybrid API and onboarding

**Objective:** make the core a library and the first five minutes real.

**In scope**

- Public library API: `run(contract, cases, workers, compare=...)` returns a `Report`.
- `Report` with `ok`, `divergences`, `errors`, `exit_code`, `to_json`, `to_junit`, `to_sarif`, `to_text`.
- CLI becomes an adapter over the library; no duplicate comparison logic.
- `parity init` template: contract, two workers, three cases that run on the first try.
- Demo scripts and a five-minute quick start.
- PyPI package `parity-harness`, console script `parity`.

**Out of scope**

- pytest/xUnit/Jest plugins.
- Multi-language SDKs.
- HTTP/MCP transports.

**Exit criterion**

- A stranger runs the demo in under five minutes on a clean clone.
- A library user runs `run()` in under ten lines and gets a `Report`.
- `parity init` produces a green project without edits.
- The CLI and the library produce the same report for the same inputs.

**Evidence:** AC-001-01, 12, 15; demo transcript; API example.

**Risks:** packaging on Windows; template drift; API instability.

**Estimate:** 4–6 days.

## Wave 5 — Community launch

**Objective:** get feedback, not revenue.

**In scope**

- Article in English and Portuguese.
- README polish: pitch, proof, quick start, limitations.
- Issue templates: bug, case proposal, worker example.
- Three `good first issue` tasks.
- Pinned “bring your contract” issue.
- PyPI release and a discussion thread.

**Out of scope**

- Paid tier, SaaS, enterprise sales.
- Plugin API, HTTP/MCP, `record`.

**Exit criterion**

- 3 external contracts or 5 issues with real cases within eight weeks.
- If neither happens, keep the repo as a portfolio/article artifact and stop expanding.

**Evidence:** issue links, article URL, install counts, discussion replies.

**Risks:** no audience; “this already exists” objection; support burden.

**Estimate:** 1–2 weeks.

## Wave 6 — Later, demand-driven

**In scope, only if asked**

- HTTP and MCP transports.
- Plugin API for comparators and reporters.
- `parity record` with `source: reference`, review workflow and warning.
- `unordered-set` / `multiset`.
- Parallel execution.
- macOS support.
- Contract registry.

**Out of scope**

- UI, dashboard, hosted service.
- A paid tier.

**Exit criterion:** a named external user asks for the capability and agrees to test it.

## Wave dependencies

| Wave | Depends on | Why |
|---|---|---|
| 1 | Wave 0 | The invariants and spec must be approved |
| 2 | Wave 1 | Comparators need the supervisor and report model |
| 3 | Wave 1, 2 | Reports need stable comparison and error taxonomy |
| 4 | Wave 1, 2, 3 | The library API wraps the same core the CLI uses |
| 5 | Wave 4 | The article needs a runnable demo |
| 6 | Wave 5 signal | Demand, not a plan |

## Definition of done per wave

- Every acceptance criterion in scope has an evidence file.
- The relevant invariants in `docs/robustness.md` are not violated.
- `parity selftest` is green.
- The mutation score is above the threshold.
- No flaky test; no retry hiding a failure.
- The demo runs on a clean clone, Windows and Linux, twice in a row.
- The README and traceability reflect the wave.
