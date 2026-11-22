# Where an LLM fits — and where it must not

- **Status:** draft
- **Owner:** architect
- **Last updated:** 2026-11-21

> The harness is not an AI product. It is the verification layer for a world where an LLM writes more of
> the code. The LLM is either the thing being verified, or a helper in the workflow — never the oracle.

## 1. The three lines

| Line | Question | LLM allowed? |
|---|---|---|
| **Workflow** | Who writes the spec, cases, workers and docs? | Yes, with human approval |
| **Worker** | Is the implementation under test LLM-generated or LLM-backed? | Yes; the harness does not care who wrote it |
| **Oracle** | What decides whether two outputs are equal? | No — the contract and a deterministic comparator |

## 2. Where it fits

| Role | What the LLM does | Guardrail |
|---|---|---|
| Spec/ADR author | Drafts, finds ambiguity, proposes alternatives | Human approves; decisions live in ADRs |
| Worker author | Ports an implementation to another language | The harness verifies; the model's confidence is irrelevant |
| Case proposer | Reads the contract and proposes edge cases | `source: llm`, `reviewedBy`; hand-derived is the default |
| Mutant proposer | Proposes plausible mutations (rounding, tie-break, locale) | The mutation is deterministic and reviewed |
| Report explainer | Summarizes a divergence, suggests a likely cause | Does not change pass/fail; the report is the source |
| Reviewer | Finds missing criteria and contradictions | Never the sole approver |

## 3. Where it must not fit

| Anti-pattern | Why it breaks the harness |
|---|---|
| LLM as comparator ("are these semantically equal?") | Non-deterministic, non-reproducible, expensive, unfalsifiable |
| LLM as oracle (generates the expected value) | Circular; encodes the model's belief, not the contract |
| LLM as pass/fail decision | The same input can produce different verdicts |
| LLM as evidence | A claim without a command, path or test is not evidence |
| LLM in the comparison core | No network, no clock, no hidden state (Constitution Article 6) |

## 4. If the worker itself is an LLM

This is the only case where the harness needs a new mode. Parity becomes **statistical**, not exact.

**What changes:**

- `nondeterministic: true` on the worker or the case.
- `runs: N` (for example, 20) and an aggregate comparator:
  - `set` for citations or capabilities that must be the same across runs;
  - `distribution` for scores or labels, with a tolerance on mean/percentiles;
  - `invariant` for properties that must always hold (for example, `grounded=false` when there is no
    citation).
- `seed`/`temperature` passthrough when the worker supports it.
- Report language: **"statistical parity (N runs)"** — never "parity".
- A risk entry: R-15.

**What does not change:**

- The contract is still the oracle.
- The comparator is still deterministic: it compares sets and distributions, not prose.
- The report still names the case and the field.

Out of scope for v0.1. Candidate for v0.3.

## 5. What the LLM is good at here

- Reading a contract and listing ambiguities: "what does 'lowercase' mean for Turkish `I`?"
- Proposing edge cases a human forgot: empty input, combining marks, 10k characters, CRLF.
- Drafting a worker in a language the team does not know.
- Explaining a divergence: "this looks like a rounding-mode difference, not a tokenizer difference."
- Writing the first draft of a spec, an ADR or a case note.

## 6. What it is bad at here

- Knowing the right expected value without the contract.
- Judging equivalence reproducibly.
- Resisting the temptation to make the test pass by changing the expectation.
- Being trusted as evidence.

## 7. The v0.1 boundary

- No model call in the comparison core.
- No API key required to build, test or run.
- No network in unit tests.
- An LLM-generated worker is welcome; the harness treats it like any other worker.
- An LLM-proposed case is welcome; it is labeled and reviewed.

## 8. Why this matters commercially

The pitch is not "AI-powered testing". It is **"the verification layer for AI-generated code"**. That is a
narrower, more defensible claim: the model writes more code; the harness proves the code matches the
contract. The value is in the proof, not in the model.

This also explains why the harness stays deterministic and cheap while the ecosystem moves toward models:
a verification layer that is itself non-deterministic is not a verification layer.

For the enterprise version of this argument — control owner, frequency, evidence and failure action — see
[`docs/enterprise-controls.md`](enterprise-controls.md).

## 9. Open questions

| Question | Proposed answer | Owner |
|---|---|---|
| Do we support `runs: N` in v0.1? | No; v0.3 | architect |
| Do we allow an LLM to propose cases in v0.1? | As a manual workflow, yes; no CLI integration | architect |
| Do we ever allow LLM-as-judge? | No in the core; a separate "quality" tool if needed | architect |
| How do we label an LLM-generated worker? | `author: llm` metadata, informational only | conformance engineer |
