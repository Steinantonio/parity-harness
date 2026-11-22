# Use cases — where parity-harness earns its keep

- **Status:** draft
- **Owner:** orchestrator
- **Audience:** maintainers, article readers, early adopters
- **Last updated:** 2026-11-22

> V1 is open source, MIT and free. There is no sales plan. The goal is to publish the CLI, write the
> article, and learn from the people who try it. This document lists the situations where the tool is
> useful, the minimum V1 needs to support each one, and the signals that tell us whether to continue.

## 1. How to read this

A use case is not a feature request. It is a situation with three properties:

1. Two or more implementations of the same contract exist.
2. The divergence is silent: the code compiles, the tests pass, the behavior differs.
3. A reproducible check would save time, money or trust.

If a situation does not have all three, it is not a use case for this tool.

## 2. Positioning (V1)

| Decision | V1 | Later, only if traction |
|---|---|---|
| License | MIT | — |
| Price | Free | No paid tier planned |
| Scope | Basic parity: contract, workers, cases, comparators, report, gate | Transports, plugins, registry |
| Success signal | Installs, issues, PRs, article replies, external contracts | Revenue is not a V1 metric |
| Distribution | GitHub + PyPI + article | Talks, workshops |

**What “basic parity” means:** the smallest **surface** that lets a stranger prove two implementations
agree on a set of cases, see a readable failure, and wire it into CI — with reliability guarantees strong
enough that a green run means something. Small surface, not small engineering. Everything else waits for a
signal.

## 3. The V1 slice

| Capability | V1 | Why |
|---|---|---|
| `parity init` | yes | The first five minutes decide adoption |
| `parity run` | yes | The core |
| `parity gate` | yes | Prevents half-applied contract changes |
| `parity mutant` | yes, one mutation | A harness that cannot fail is not a harness |
| `parity doctor` | yes | Encoding and environment problems are the first support burden |
| `parity selftest` | yes | A harness that cannot prove itself is not trustworthy |
| `parity explain` | yes | Diagnosis: comparator, blind spot, example |
| Workers over stdio | yes | Language-agnostic |
| `ids`, `exact`, `json-subset`, `tolerance` | yes | Rankings, tokens, structured payloads, floats |
| `mask` for volatile fields | yes | False-positive control |
| `unordered-set` | later | Useful, but its duplicate semantics need a `multiset` decision |
| Text + JSON report | yes | Human + machine |
| JUnit + SARIF | yes | Pipeline is the primary value surface |
| Library API (`run()` → `Report`) | yes | Hybrid: core library + CLI |
| HTTP/MCP transports | later | Only if users ask |
| Plugin API | later | Only after a third-party request |
| `parity record` | later | Dangerous default; needs a review workflow |

This table is the contract with the reader: if it is not here, it is not in V1.

## 4. The use cases

| # | Situation | What is compared | Why it hurts today | V1 support | LLM role | Demand signal |
|---|---|---|---|---|---|---|
| 1 | **Multi-language SDK** | error mapping, retry, pagination, serialization | each SDK has its own tests; drift is silent | `exact` / `json-subset`; one worker per language | writes the SDK or the port | issue asking for a Go/TS worker |
| 2 | **MCP server parity** | tool schemas, error codes, citations | Python and TS/.NET servers drift; clients see different behavior | stdio workers; `json-subset` / `ids` | writes the server | MCP community asks for a conformance suite |
| 3 | **AI-generated port** | behavior of the port vs the reference | compiles, generated tests pass, edge cases differ | hand-derived cases + `exact` / `tolerance` | the worker under test | “I used an LLM to port X” |
| 4 | **Domain algorithm** | pricing, tax, scoring, ranking | rounding, locale, order | `exact` / `tolerance` / `ids` | writes the second implementation | fintech/insurance team asks |
| 5 | **Stack migration** | legacy vs new implementation | rewrite and hope | two workers, same cases | assists the rewrite | migration post or issue |
| 6 | **OSS conformance suite** | contributor PR vs contract | PRs break parity silently | `parity run` in CI; cases in the repo | contributors use agents; the suite is the guard | maintainer asks to host a contract |
| 7 | **Data pipeline** | pandas vs Spark transformation | sampled outputs differ | `tolerance` / `json-subset` on sampled rows | writes the transformation | data team asks |
| 8 | **Edge/cloud protocol** | C client vs Go server | interop bugs | `exact` on bytes/JSON; `ids` on sequences | writes the client | embedded/IoT team asks |

### 4.1 Multi-language SDK

A company ships the same API client in Python, TypeScript and Go. The contract says: a `429` becomes a
retry with exponential backoff, three attempts, jitter of 0–100 ms. Each SDK implements the sequence
differently. The harness compares the **decision sequence** (attempt, wait, attempt) with `ids`, not the
wall-clock time. V1 needs one worker per language and a normalized payload; it does not need HTTP.

### 4.2 AI-generated port

An agent ports a Python library to Rust. It compiles, the generated tests pass, and the port uses `f64`
where the original uses decimal. The harness runs the hand-derived cases and finds the divergence at the
rounding boundary. The value is not “the agent wrote code”; it is **proving the generated code is
equivalent**.

### 4.3 Stack migration

A team is moving a freight calculator from Java to Kotlin. Before the cutover, the harness runs 200 cases
against both implementations and produces a report. The cutover stops being faith and becomes evidence.
V1 needs two workers and a stable contract; it does not need a deployment story.

## 5. Which three lead the article

| Order | Use case | Why it leads |
|---|---|---|
| 1 | AI-generated port | Timely, relatable, the hook: “the port compiled and passed its tests — and was still wrong” |
| 2 | Multi-language SDK | Broad, easy to explain, easy to measure |
| 3 | MCP server parity | The demo is already MCP/RAG; concrete and current |

The article structure:

1. **Hook** — an LLM port that compiles, passes its tests, and is still wrong.
2. **Problem** — silent behavioral drift; why per-language tests and captured snapshots do not catch it.
3. **Demo** — two workers, ten cases, one mutation; show the report.
4. **What it proves / what it does not** — agreement with a contract, not correctness.
5. **Call to action** — “bring your contract”: open an issue with a case, or a worker in your language.

## 6. Demand signals

| Signal | Weak | Strong |
|---|---|---|
| GitHub stars | 50 | 500+ |
| Issues with a real contract | 1 | 5+ |
| External worker (not Python/Node) | 1 | 3+ |
| Article replies with a use case | 3 | 20+ |
| PRs adding cases | 1 | 5+ |
| Someone runs it in CI | 0 | 3+ |

**Decision rule:** after eight weeks, continue to v0.2 if there are **three external contracts** or **five
issues with real cases**. If not, keep the repo as a portfolio and article artifact and stop expanding.

## 7. Anti-use cases

| Situation | Why not |
|---|---|
| A single implementation | There is nothing to compare |
| API schema conformance | Pact and Specmatic are better at request/response contracts |
| Quality evaluation | “Is this answer good?” is an eval problem, not a parity problem |
| Security scanning | SAST and dependency scanners cover it |
| Performance benchmarking | The harness compares results, not latency |
| Non-deterministic LLM workers in V1 | Needs `runs: N` and statistical comparators; v0.3 |

## 8. Launch checklist (V1)

- [ ] `README.md` with a five-minute path: install, `parity init`, `parity run`, `parity mutant`.
- [ ] `examples/` with two workers (Python and Node) and ten cases.
- [ ] PyPI package `parity-harness`, console script `parity`.
- [ ] MIT license and a short `CONTRIBUTING.md`.
- [ ] Issue templates: `bug`, `case-proposal`, `worker-example`.
- [ ] One article draft in English; one Portuguese version.
- [ ] A “bring your contract” issue pinned in the repository.
- [ ] A `good first issue` label with three concrete tasks.

## 9. Related documents

- [`docs/brief.md`](brief.md) — why the project exists and who it is for.
- [`docs/llm-role.md`](llm-role.md) — where the LLM fits and where it must not.
- [`docs/enterprise-controls.md`](enterprise-controls.md) — how an adopter can use it as a control.
- [`docs/research/0003-case-catalog.md`](research/0003-case-catalog.md) — the technical cases V1 must pass.
- [`docs/research/0004-competitive-landscape.md`](research/0004-competitive-landscape.md) — what already
  exists, and what the article must not claim.
- [`docs/roadmap.md`](roadmap.md) — phases and exit criteria.

## 10. Open questions

| Question | Proposed answer | Owner |
|---|---|---|
| Publish the article before or after the CLI? | After a runnable demo; the article needs a real transcript | orchestrator |
| Which channel first? | GitHub + one technical community, then a second | orchestrator |
| What is the “bring your contract” ask? | An issue with a contract, two workers and five cases | orchestrator |
| Do we accept external workers in V1? | Yes, if they speak the protocol; no harness changes | architect |
| What would make us stop? | Eight weeks without three external contracts or five real-case issues | orchestrator |
