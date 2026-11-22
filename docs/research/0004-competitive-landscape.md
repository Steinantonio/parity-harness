# Research 0004 — Competitive landscape

- **Status:** draft
- **Owner:** orchestrator
- **Question:** what already exists, what overlaps, and what we must not claim to have invented
- **Last updated:** 2026-11-21

## 1. Executive summary

There is **no single open-source CLI that matches the whole `parity-harness` idea**, but every part of
the idea exists somewhere:

- **Differential testing** is a named technique from 1998 (McKeeman) and has been used at scale for
  compilers (Csmith) and distributed systems.
- **Cross-language conformance suites** are standard practice: Protobuf, JSON Schema, WebSocket (Autobahn),
  MCP, W3C and Java TCKs all ship language-agnostic test suites.
- **SDK contract testing** is a commercial category: Speakeasy, Stainless, Fern, PactFlow and Specmatic.
- **Internal parity harnesses** are rebuilt by many teams: hgraph, GoldenMatch, herdr-annotate, cognee,
  HelixDB, Conduit, Ably, Flagsman, Cendor, Bunqueue.
- **The closest generic product is `difftest`** (MIT, Rust, 2026): run two programs with the same inputs,
  compare stdout and exit code. It has 0 stars and its last push was April 2026.

The defensible claim is not “we invented this”. It is:

> Differential testing is old. Cross-language conformance suites exist. What is missing is a small,
> open-source CLI that makes **algorithmic parity** a five-minute setup: an external contract, hand-derived
> cases, explicit comparators, a version gate and a mutant that proves the suite can fail.

## 2. Method

- Sources: vendor documentation, GitHub repositories, academic papers and standards suites, read on
  2026-11-21.
- GitHub metrics: `api.github.com/repos/<owner>/<repo>` on 2026-11-21.
- “Direct” means: a tool a user could reasonably choose instead of `parity-harness` for the same job.
- “Adjacent” means: a tool that solves a neighboring problem and is often mentioned in the same
  conversation.
- “Prior art” means: a standard, academic technique or domain-specific suite that establishes the idea.

## 3. Taxonomy

| Category | Examples | Relationship |
|---|---|---|
| Generic differential CLI | `difftest`, `Diferencia`, `DIFFER`, `diff <(a) <(b)` | Direct, at the basic level |
| Cross-language conformance harness (internal) | hgraph, GoldenMatch, herdr-annotate, cognee, HelixDB, Conduit, Ably, Flagsman, Cendor, Bunqueue | Proof the problem is real; not products |
| SDK generation + contract tests | Speakeasy, Stainless, Fern, Glotto, SDK Parity | Adjacent, commercial |
| API contract testing | Pact/PactFlow, Specmatic, Spring Cloud Contract, Dredd, Schemathesis, Microcks | Adjacent, different object |
| Snapshot / approval / golden master | ApprovalTests, Jest snapshots, Insta, syrupy | Adjacent, single-language |
| Standards conformance suites | MCP conformance, JSON Schema Test Suite, Protobuf conformance, Autobahn, W3C, TCK | Prior art, domain-specific |
| Academic / foundational | McKeeman 1998, Csmith 2011, compiler-testing survey 2020, metamorphic testing | Prior art |
| Correctness platforms | Antithesis, Jepsen | Adjacent, high-end |

## 4. Direct competitors

### 4.1 `difftest` — the closest product

- **What:** a Rust CLI that runs two programs with the same inputs and compares stdout, exit code and
  (optionally) stderr. `cargo install difftest`; `difftest ./old ./new --inputs ...`.
- **Why it matters:** its README is aimed at the same audience — “differential testing for the AI rewrite
  era”, language migrations, refactoring, compiler testing. It is MIT, zero config, CI-friendly.
- **Maturity:** created 2026-03-14, last push 2026-04-09, **0 stars, 0 forks** (GitHub API, 2026-11-21).
- **Overlap:** language-agnostic, process-based, CI exit codes, the AI-rewrite use case.
- **Gap:** no external contract, no expected values, no comparators beyond stdout equality, no
  `contractVersion` gate, no mutant, no structured report, no case notes.
- **Honest read:** for a quick “did the rewrite change stdout?” smoke test, `difftest` is the right tool.
  For a contract-based conformance suite with rankings, tolerances, edge cases and audit evidence, it is
  not enough.
- **Source:** <https://github.com/nalediym/difftest>

### 4.2 `serify` — the closest harness shape

- **What:** a cross-language serialization conformance harness. You write a small worker per language; the
  CLI drives all workers through the same cases and compares bytes.
- **Why it matters:** its worker/NDJSON shape is almost identical to the one proposed in ADR-0002.
- **Maturity:** created 2026-06-29, last push 2026-09-24, **2 stars, 0 forks**, Apache-2.0.
- **Overlap:** worker processes, language-agnostic, conformance.
- **Gap:** serialization only; no contract document, no hand-derived expectations, no comparator registry,
  no gate, no mutant; very early.
- **Source:** <https://github.com/chengxilo/serify>

### 4.3 `Specmatic` — contract-first, including MCP

- **What:** “spec as contract” for OpenAPI, WSDL, MCP, gRPC, GraphQL and AsyncAPI; contract testing and
  service virtualization; OSS core + enterprise.
- **Maturity:** established vendor; enterprise pricing around US$10–50/user/month.
- **Overlap:** contract-first, CI, MCP support.
- **Gap:** it validates API schema and request/response contracts, not algorithmic output (tokenization,
  ranking, pricing). No hand-derived vectors, no mutant.
- **Honest read:** complementary. If the claim is “the API matches the spec”, use Specmatic. If the claim
  is “two algorithms return the same answer”, use a parity harness.
- **Sources:** <https://specmatic.io/pricing/>, <https://docs.specmatic.io/>

### 4.4 Official MCP conformance suite

- **What:** the MCP project’s conformance framework for clients and servers, with suites (`core`, `auth`,
  `extensions`), a GitHub Action, expected-failure baselines and SDK tiering.
- **Maturity:** created 2025-07-10, actively maintained, **150 stars, 125 forks**.
- **Overlap:** MCP, conformance, CI.
- **Gap:** it tests one implementation against the protocol specification; it does not compare two
  implementations’ domain outputs (ranking, citations, scoring) against a shared contract.
- **Honest read:** use it for protocol conformance; use `parity-harness` for behavioral parity between
  two servers.
- **Source:** <https://github.com/modelcontextprotocol/conformance>

### 4.5 Speakeasy SDK contract testing

- **What:** generates and runs contract tests for SDKs, using OpenAPI and Arazzo; enterprise tier and
  add-on.
- **Maturity:** commercial, beta, supports TypeScript, Python, Go, Java, Ruby, C#.
- **Overlap:** multi-language SDK testing, CI.
- **Gap:** generated from OpenAPI, focused on successful scenarios; not hand-derived algorithmic parity;
  commercial.
- **Source:** <https://www.speakeasy.com/docs/sdk-contract-testing>

### 4.6 Pact / PactFlow

- **What:** consumer-driven contract testing, a broker, bi-directional contract testing.
- **Maturity:** established; PactFlow Team around US$127/month.
- **Overlap:** contract testing, CI.
- **Gap:** service interactions and message contracts, not algorithmic parity; broker-centric.
- **Source:** <https://pactflow.io/pricing/>

## 5. Adjacent tools

| Tool | What it does | Why it is not the same |
|---|---|---|
| Stainless | Generates SDKs and endpoint tests | Generated from OpenAPI; not a contract-based parity runner |
| Fern | Generates SDKs with unit and mock-server tests | Same; wire tests, not algorithm parity |
| Glotto | SDK generation with cross-language contract tests | Generation-first; not a generic CLI |
| SDK Parity | Compares SDK generators side by side | Compares generators, not implementations |
| ApprovalTests | Approval/snapshot testing in one language | Single-language; no cross-language worker protocol |
| Jest / Insta / syrupy | Snapshot testing | Single-language; no contract |
| Dredd | API blueprint testing | HTTP schema; not algorithm output |
| Schemathesis | Property-based API testing from OpenAPI | API surface; not two implementations |
| Microcks | API mocking and contract testing | Service virtualization; not algorithm parity |
| Antithesis | Deterministic simulation testing | Whole-system simulation; US$2,999/month; not a lightweight CLI |
| Jepsen | Distributed systems correctness | Fault injection and consistency; not parity |

## 6. Prior art

### 6.1 Academic

- **McKeeman, “Differential Testing for Software” (1998)** — names the technique: two or more comparable
  systems, same mechanically generated cases, compare results. This is the origin of the idea.
  <https://www.cs.tufts.edu/comp/150FP/archive/bill-mckeeman/DifferentailTesting.pdf>
- **Csmith (2011)** — random C program generation plus differential testing across compilers; 325+ bugs
  reported. <https://github.com/csmith-project/csmith>
- **A Survey of Compiler Testing (CSUR 2020)** — taxonomy of differential testing (cross-compiler,
  cross-optimization, cross-version). <https://dl.acm.org/doi/fullHtml/10.1145/3363562>
- **Metamorphic testing** — adjacent technique when no oracle exists; useful when the contract cannot
  state the expected value.

### 6.2 Standards suites

| Suite | Domain | What it proves | Maturity |
|---|---|---|---|
| [JSON Schema Test Suite](https://github.com/json-schema-org/JSON-Schema-Test-Suite) | JSON Schema validators | Language-agnostic test cases; implementers convert them to their framework | 757 stars, active since 2012 |
| [Protobuf conformance](https://github.com/protocolbuffers/protobuf/tree/main/conformance) | Protobuf implementations | 2,000+ tests over binary and JSON wire formats; testee communicates over a pipe | Part of Protobuf; [bufbuild runner](https://github.com/bufbuild/protobuf-conformance) |
| [Autobahn Testsuite](https://github.com/crossbario/autobahn-testsuite) | WebSocket (RFC 6455) | 500+ protocol conformance cases | 1,698 stars, active since 2012 |
| [MCP conformance](https://github.com/modelcontextprotocol/conformance) | MCP clients and servers | Protocol scenarios, suites and SDK tiers | 150 stars, active |
| W3C test suites | Web standards | Cross-implementation conformance | Long-standing |
| Java TCK | Jakarta/Java APIs | Compatibility of implementations | Long-standing |

These suites prove the **pattern** is standard: one language-agnostic corpus, many implementations, a
runner, a report. What they do not provide is a **generic** harness for an arbitrary contract.

### 6.3 Internal harnesses (evidence of demand)

| Project | What it compares | Public signal |
|---|---|---|
| [hgraph](https://hgraph.readthedocs.io/en/latest/developer_guide/parity_testing.html) | Python vs C++ runtime, Hypothesis recipes | Documented in the repo |
| [GoldenMatch](https://docs.bensevern.dev/docs/concepts/cross-language-parity) | Python vs TypeScript pipeline | Documented |
| [herdr-annotate](https://deepwiki.com/plannotator/herdr-annotate/4.3-typescript-rust-parity-verification) | TypeScript vs Rust | `scripts/parity-lite.py` |
| [cognee](https://deepwiki.com/topoteretes/cognee-rs/10.3-cross-sdk-parity-harness) | Python vs Rust SDK, DB/vector/graph state | 33k stars |
| [HelixDB](https://deepwiki.com/HelixDB/helix-db/6.2-sdk-parity-testing) | Rust, TypeScript, Go, Python SDKs | 6.3k stars |
| [Conduit](https://github.com/ConduitIO/conduit/pull/2948) | Six SDKs, conformance runner + mutant plugins | Public PR |
| [Ably](https://ably.com/blog/universal-test-suite-for-ably-sdks) | 11 SDKs, universal test suite | Public blog |
| [Flagsman](https://flagsman.com/blog/cross-language-conformance-testing) | 12 engines, generated corpus | Public blog |
| [Cendor](https://cendor.ai/docs/languages/) | Python/TypeScript parity | Public docs |

Every one of these rebuilt the same shape. That is the strongest argument for a generic CLI — and the
strongest warning that the problem is real but each team solves it locally.

## 7. Comparison matrix

`●` = native, `◐` = partial/possible, `○` = absent, `—` = not applicable.

| Capability | parity-harness (planned) | difftest | serify | Specmatic | PactFlow | MCP conformance | Speakeasy | Antithesis |
|---|---|---|---|---|---|---|---|---|
| Language-agnostic process | ● | ● | ● | ◐ | ◐ | ● | ● | ● |
| External contract document | ● | ○ | ◐ | ● | ● | ● | ● | ○ |
| Hand-derived expectations | ● | ○ | ○ | ○ | ○ | ○ | ◐ | ○ |
| Explicit comparators | ● | ◐ | ● | ● | ● | ● | ● | ● |
| `contractVersion` gate | ● | ○ | ◐ | ● | ● | ● | ● | ◐ |
| Mutant / prove it can fail | ● | ○ | ○ | ○ | ○ | ◐ | ○ | ● |
| JUnit / SARIF | ● (planned) | ○ | ○ | ● | ● | ● | ● | ○ |
| Open source | ● (MIT) | ● (MIT) | ● (Apache) | ◐ | ◐ | ● | ◐ | ○ |
| MCP-specific | ◐ (later) | ○ | ○ | ● | ○ | ● | ○ | ○ |
| Algorithmic parity | ● | ● | ● | ○ | ○ | ○ | ○ | ● |

The matrix is the argument: no column has all the `●` in the rows that matter for algorithmic parity.

## 8. What is actually new

Not the technique. Not the conformance suite. Not the worker protocol. The **packaging**:

1. **A small-surface, MIT, language-agnostic CLI with strong reliability guarantees** where the contract is
   an external document, not a schema in a vendor platform.
2. **Hand-derived expectations as the default**, with `reference`/`llm` modes labeled and reviewed.
3. **A comparator registry** that makes the claim explicit (`ids`, `exact`, `json-subset`, `tolerance`,
   `unordered-set`).
4. **A version gate** that fails before any case runs.
5. **A mutant command** that proves the suite can fail — the anti-false-green control.
6. **A five-minute path** from `init` to a CI gate, with no account, no key, no cloud.

That combination is not common in a single open-source CLI. It is not “invention”; it is **packaging and
focus**.

Small surface is not small engineering. The V1 may carry more code, dependencies and tests than a minimal
diff tool if that buys determinism, a self-test and a mutation score. The point is a small **API**, not a
fragile implementation.

## 9. What we must not claim

| Avoid | Say instead |
|---|---|
| “We invented differential testing” | “Differential testing is a 1998 technique (McKeeman); we package it for algorithmic parity.” |
| “The first cross-language parity harness” | “Cross-language conformance suites exist (Protobuf, JSON Schema, Autobahn, MCP); we make the pattern generic and contract-first.” |
| “Unique” | “The combination of external contract, hand-derived cases, explicit comparators, version gate and mutant is uncommon in one open-source CLI.” |
| “Prevents LLM errors” | “Catches behavioral divergence between an LLM-generated implementation and a contract.” |
| “Replaces Pact/Specmatic” | “Complementary: they check API schemas; we check algorithm output.” |
| “Works for any language” | “Works for any language that can speak the worker protocol; Python, Node and .NET first.” |
| “Certified” | “Matched against a frozen contract; not a proof of correctness.” |

## 10. Positioning and article framing

**One sentence:**

> Differential testing is old; cross-language conformance suites exist. `parity-harness` is the small,
> open-source CLI that makes algorithmic parity a five-minute setup — contract first, hand-derived cases,
> explicit comparators, and a mutant that proves the suite can fail.

**Article outline:**

1. The hook: an LLM port that compiled, passed its tests, and was still wrong.
2. The prior art: McKeeman 1998, Csmith, Protobuf/JSON Schema/MCP conformance, `difftest`, `serify`.
3. The gap: those tools are domain-specific, vendor-specific, or compare stdout only; none gives you a
   contract-first, comparator-based, falsifiable suite in five minutes.
4. The demo: two workers, ten cases, one mutation.
5. What it proves and what it does not.
6. Call to action: bring your contract.

## 11. Implications for V1

- **Cite the prior art in the README.** It builds trust and prevents the “this already exists” objection.
- **Differentiate from `difftest` explicitly.** It is the closest product; explain why contract + cases +
  comparators + gate + mutant is a different job.
- **Do not compete with MCP conformance.** Use it for protocol conformance; position parity as the
  behavioral layer on top.
- **Keep the first demo domain-neutral.** A RAG example looks like a RAG tool; a tokenizer or pricing
  example looks like a general harness.
- **Publish the comparison table.** It is the clearest answer to “how is this different?”.

## 12. Sources

**Direct:** [difftest](https://github.com/nalediym/difftest) · [serify](https://github.com/chengxilo/serify) ·
[Specmatic](https://specmatic.io/pricing/) · [MCP conformance](https://github.com/modelcontextprotocol/conformance) ·
[Speakeasy SDK contract testing](https://www.speakeasy.com/docs/sdk-contract-testing) ·
[PactFlow](https://pactflow.io/pricing/)

**Adjacent:** [Stainless tests](https://www.stainless.com/docs/guides/tests) ·
[Fern testing](http://buildwithfern.com/learn/sdks/deep-dives/testing) ·
[Glotto comparison](https://glotto.dev/docs/sdk-generation-comparison/) ·
[SDK Parity](https://sdkparity.com/compare) · [Antithesis](https://antithesis.com/pricing/)

**Prior art:** [McKeeman 1998](https://www.cs.tufts.edu/comp/150FP/archive/bill-mckeeman/DifferentailTesting.pdf) ·
[Csmith](https://github.com/csmith-project/csmith) ·
[Compiler testing survey](https://dl.acm.org/doi/fullHtml/10.1145/3363562) ·
[JSON Schema Test Suite](https://github.com/json-schema-org/JSON-Schema-Test-Suite) ·
[Protobuf conformance](https://github.com/protocolbuffers/protobuf/tree/main/conformance) ·
[Autobahn](https://github.com/crossbario/autobahn-testsuite)

**Internal harnesses:** [hgraph](https://hgraph.readthedocs.io/en/latest/developer_guide/parity_testing.html) ·
[GoldenMatch](https://docs.bensevern.dev/docs/concepts/cross-language-parity) ·
[herdr-annotate](https://deepwiki.com/plannotator/herdr-annotate/4.3-typescript-rust-parity-verification) ·
[cognee](https://deepwiki.com/topoteretes/cognee-rs/10.3-cross-sdk-parity-harness) ·
[HelixDB](https://deepwiki.com/HelixDB/helix-db/6.2-sdk-parity-testing) ·
[Conduit](https://github.com/ConduitIO/conduit/pull/2948) ·
[Ably](https://ably.com/blog/universal-test-suite-for-ably-sdks) ·
[Flagsman](https://flagsman.com/blog/cross-language-conformance-testing)
