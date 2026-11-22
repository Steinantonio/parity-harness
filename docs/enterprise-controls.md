# Enterprise controls — how parity prevents LLM behavioral drift

- **Status:** draft
- **Owner:** architect
- **Audience:** tech leads, platform engineers, security/risk, audit, procurement
- **Last updated:** 2026-11-21

> The CLI does not stop an LLM from making mistakes. It stops a **behavioral** mistake from reaching
> production without a reproducible, auditable check.

> **Scope note:** V1 is open source, MIT and free. This document describes how an adopter can use the CLI
> as a control; it is not a commercial offering or a sales plan.

## 1. The question this answers

Large companies are using LLMs to write code, port libraries, generate SDKs and build MCP servers. The
first wave of controls focuses on the code itself: compilation, type checks, unit tests, SAST, dependency
scanning, secret scanning. Those controls catch **factual** and **security** errors. They do not catch the
error that matters most for parity: **two implementations of the same contract behave differently on an
edge case, and both pass their own tests.**

This document describes where `parity-harness` fits in an enterprise control stack, what evidence it
produces, and what it explicitly does not cover.

## 2. Three classes of LLM error

| Class | Example | First control | Parity covers? |
|---|---|---|---|
| **Factual / syntactic** | hallucinated API, wrong import, type mismatch | compiler, type-checker, linter | No |
| **Behavioral** | rounding, locale, ranking order, missing field, error code | unit tests, if independent | **Yes** |
| **Judgment / quality** | biased summary, unsafe content, unhelpful answer | evals, red team, human review | No |

The behavioral class is the silent one: the code compiles, the generated tests pass — because they were
generated from the same misunderstanding — and the divergence appears only in production or at a customer.

## 3. Where parity sits in the control stack

```
LLM writes code
   │
   ├─ compiler / type-checker ........ factual errors
   ├─ unit tests ..................... local intent (may be circular)
   ├─ parity-harness ................. behavioral equivalence  ◄── this document
   ├─ SAST / deps / secrets .......... security errors
   ├─ evals / red team ............... quality and judgment
   └─ human review ................... accountability
```

Parity is not a replacement for any of these. It is the layer that answers: *do the implementations agree
with the same external contract, on the same cases, reproducibly?*

## 4. Failure mode → control → evidence

| Failure mode | Control | Evidence | Failure action |
|---|---|---|---|
| Different rounding | case with `exact` or `tolerance` | report names case and field | block merge |
| Locale-sensitive lowercase | differential fixture + `exact` | `tokenize-turkish-i` case | block merge |
| Different ranking order | `ids` comparator | ordered identifier sequence | block merge |
| Extra or missing field | `json-subset` | field diff | block merge |
| Different error code | `exact` on `error.code` | expected vs actual code | block merge |
| Test generated from the same misunderstanding | hand-derived vectors, `source: hand` | `note` per case + review | reject the case |
| Green suite that cannot fail | `parity mutant` | mutation detected / not detected | fix the harness |
| Half-applied contract change | version gate | exit `3`, zero cases executed | block release |
| Worker hang or crash | timeout + kill tree | `worker-error` + stderr tail | block merge |
| Regression after model upgrade | re-run suite on model change | report diff | block deploy |

## 5. Control card

A control is not a test. It has an owner, a frequency, an evidence artifact and a failure action.

| Field | Value |
|---|---|
| **Control name** | Behavioral parity for LLM-generated implementations |
| **Objective** | Prove that a generated implementation matches the contract on the agreed cases |
| **Owner** | Platform engineering / architecture review |
| **Frequency** | Every PR touching a worker or the contract; every release; every model upgrade |
| **Evidence** | `parity-report.json`, contract version, cases hash, worker versions, OS/runtime, date |
| **Failure action** | Block merge/release; open a ticket with the report; waive only with written approval |
| **Review** | Quarterly, or when the contract changes |

## 6. Workflow integration

### 6.1 PR gate

- **Trigger:** a PR changes a worker, a case or the contract.
- **Command:** `parity run --report junit --report sarif`.
- **Evidence:** JUnit/SARIF attached to the PR; exit code.
- **Failure action:** the required check fails; merge is blocked.

### 6.2 Release gate

- **Trigger:** a release candidate.
- **Command:** `parity gate && parity run --all`.
- **Evidence:** report attached to the release record; contract version pinned.
- **Failure action:** release blocked on exit `1`, `2` or `3`.

### 6.3 Model upgrade gate

- **Trigger:** the model or version used to generate a worker changes.
- **Command:** re-run the same suite; diff the reports.
- **Evidence:** before/after report; a new divergence is a regression.
- **Failure action:** deploy blocked until the divergence is explained or the contract is updated.

### 6.4 Vendor / outsourcing gate

- **Trigger:** a vendor delivers a port or an SDK.
- **Command:** run the same suite in the vendor's repository, with the same contract version.
- **Evidence:** report signed by both parties; the vendor cannot change the cases.
- **Failure action:** acceptance withheld.

### 6.5 Migration gate

- **Trigger:** legacy → new stack.
- **Command:** run the suite against both implementations.
- **Evidence:** report with both worker ids.
- **Failure action:** cutover blocked.

### 6.6 Audit evidence

- **Trigger:** internal or external audit.
- **Command:** `parity report --json` (already produced by CI).
- **Evidence:** contract, cases, report, worker versions, hash, date.
- **Failure action:** none; the evidence is the artifact.

## 7. Illustrative scenario

> Illustrative, not a case study. The numbers show the shape of the control, not a measured result.

A bank has a credit-limit engine in Python. An LLM generates a TypeScript port for the customer portal.

- **Contract:** half-up rounding, 2-decimal currency, limit applied after tax, stable error codes.
- **Cases:** 180 hand-derived vectors, including zero, negative, exact-cent, locale and missing-field cases.
- **First `parity run`:** three divergences.

| Case | Field | Python | TypeScript |
|---|---|---|---|
| `limit-rounding` | `approvedAmount` | `"1500.00"` | `"1499.99"` |
| `limit-locale` | `reason` | `"LIMITE_INSUFICIENTE"` | `"LIMIT_INSUFFICIENT"` |
| `limit-zero` | `approvedAmount` | `"0.00"` | `null` |

- Merge blocked; the report names the case and the field; the team fixes the port, not the test.
- `parity mutant` runs nightly to prove the suite still detects a mutation.

The question changes from "do we trust the LLM?" to "does the port match the contract, and where is the
evidence?".

## 8. Enterprise buying criteria

| Criterion | How the CLI answers | What to ask in a pilot |
|---|---|---|
| **On-prem / air-gapped** | Local CLI, no cloud, no API key | Run with the network disabled |
| **No data egress** | Code and cases stay on the machine | Packet capture / proxy logs |
| **Deterministic** | Pure comparison core; same inputs, same report | Run twice, diff the JSON |
| **Audit trail** | JSON/JUnit/SARIF + contract + cases + versions | Hand the report to audit |
| **CI-native** | Exit codes, JUnit, SARIF | Wire it into one pipeline |
| **Cost** | Zero per run; no paid dependency | Run the pilot suite on a laptop, with no cloud |
| **Language coverage** | Worker is a process; Python, Node, .NET first | Add a worker the vendor wrote |
| **Scale** | Target 1,000 cases × 5 workers | Measure on the pilot repository |
| **Support** | Commercial support/audit is separate from the MIT core | Ask for an SLA only if needed |

## 9. What it does not cover

| Risk | Why not |
|---|---|
| **Wrong contract** | Both implementations agree on the same mistake; the contract is the only defense |
| **Insecure code** | Unless the contract covers security behavior, parity does not see it |
| **Semantic quality** | "Bad summary" or "biased answer" is not a contract divergence |
| **Prompt injection** | Input control, not output equivalence |
| **Performance** | The CLI compares results, not latency |
| **Non-deterministic LLM workers** | Needs statistical mode (`runs: N`, `set`/`distribution`); v0.3 |
| **Data leakage** | The CLI does not see prompts; data policy is a separate control |

## 10. Two-week pilot

### Week 1 — prove the mechanism

1. Pick one contract with two implementations, or one implementation and one LLM-generated port.
2. Freeze the contract; write 30 hand-derived cases, including five ugly ones.
3. Run `parity run` locally; record every divergence.
4. Run `parity mutant`; prove the suite can fail.

### Week 2 — prove the control

5. Wire `parity run` into one CI pipeline with JUnit/SARIF.
6. Produce a report for a reviewer who did not write the cases.
7. Review with security/audit: does the evidence answer "how do you know?".
8. Decide: adopt, extend, or stop.

**Success criteria**

- At least one real divergence found, or a documented reason why none exists.
- A non-author can read the report and reproduce the failure.
- No data leaves the environment.
- The gate blocks a deliberate mutation.

**Stop criteria**

- The contract cannot be written without ambiguity.
- The cases take more than two days for 30 cases.
- The report requires the author to interpret.
- The team cannot agree on a failure action.

## 11. Open questions

| Question | Owner |
|---|---|
| Who owns the contract and approves changes? | architecture review |
| What is the failure action for a known divergence? | engineering leadership |
| How long is the report retained? | audit/compliance |
| Is an LLM worker in scope? | platform engineering |
| Is the CLI required for every generated port, or only critical ones? | risk |

## 12. Related documents

- [`docs/llm-role.md`](llm-role.md) — where the LLM fits and where it must not.
- [`docs/comparators.md`](comparators.md) — how equality is declared.
- [`docs/risks.md`](risks.md) — R-01, R-15, R-16, R-17.
- [`docs/adr/0004-report-format-and-ci-gate.md`](adr/0004-report-format-and-ci-gate.md) — reports and exit codes.
- [`specs/001-harness-core/spec.md`](../specs/001-harness-core/spec.md) — acceptance criteria.
