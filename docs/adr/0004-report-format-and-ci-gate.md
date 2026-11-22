# ADR 0004 — Report format and CI gate

- **Status:** Accepted
- **Date:** 2026-11-21
- **Deciders:** repo owner
- **Contract impact:** defines exit codes and report formats

## Context

A harness that only prints to stdout is hard to adopt. Teams already have a CI UI, a code scanning tab and
a test report viewer. If a divergence only exists in a terminal log, it is invisible to the people who did
not run the command.

The demo's parity runner prints `OK`/`FAIL` lines and exits `1` (`tests/conformance/parity_runner.py:47-98`).
That is enough for a demo and not enough for a product.

## Decision

1. **Text is the default report.** A human runs the command and reads the first divergence.
2. **Three machine formats:** JSON (full model), JUnit XML (test runners), SARIF (code scanning).
3. **Exit codes are stable and documented:**

   | Code | Meaning |
   |---|---|
   | `0` | All cases matched |
   | `1` | At least one divergence |
   | `2` | Config, case, protocol or worker error |
   | `3` | `contractVersion` mismatch (gate) |
   | `4` | Internal harness error (a bug in the harness, not in the user's code) |

4. **The report model is format-independent.** Reporters render the same model; they never compare.
5. **No wall-clock timestamp in JSON by default.** Determinism (AC-001-09) matters more than a timestamp;
   `--timestamp` adds one explicitly.
6. **SARIF rule ids are case ids.** A case is a rule; a worker is a location. This makes a divergence
   appear as a code-scanning finding on the worker's file.
7. **JUnit uses one test case per case × worker.** A divergence is a `<failure>` with the case id and the
   field; a worker error is an `<error>`.

## Consequences

**Good**

- A divergence appears where the team already looks: the PR check, the test report, the code scanning tab.
- Exit codes make the CLI composable in shell scripts and CI.
- The report model is testable without rendering.

**Bad**

- Four formats are four schemas to validate; JUnit and SARIF have version-specific details.
- SARIF locations require a mapping from worker id to file path; the config must provide it or the report
  degrades to a logical location.
- A stable rule id means case ids are an API; renaming a case breaks history.

## Alternatives rejected

| Alternative | Why rejected |
|---|---|
| Text only | Not consumable by CI; the demo's limitation, not a design |
| JSON only | Humans need a readable default; JSON is for machines |
| HTML report | Out of scope for v0.1; a docs site can render JSON later |
| One exit code for every failure | CI cannot distinguish a divergence from a broken config |
| Timestamp always present | Breaks byte-identical reports and makes snapshot tests noisy |

## Follow-up

- JUnit and SARIF are V1 formats; schema validation in CI is part of Wave 3. SPEC-002 adds the GitHub
  Action and native annotations.
- `docs/comparators.md` and the report docs share the same field names.
- A future `parity report --from report.json` can re-render without re-running.

## Amendment (2026-11-22) — exit `4` and the V1 cut

The pipeline is the primary value surface, so JUnit and SARIF move from “later” to V1. The exit-code table
gains `4` for an internal harness error: a bug in the harness must never be reported as a divergence (`1`)
or as a user configuration error (`2`). The distinction is what protects the user's trust when the tool
itself is wrong.
