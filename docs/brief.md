# Brief — why parity-harness exists

- **Status:** draft
- **Owner:** architect
- **Last updated:** 2026-11-21

## 1. Context

The reference demo, [mcp-rag-showcase](https://github.com/Steinantonio/mcp-rag-showcase), implements one
retrieval contract twice — Python and C# — and proves they return the same `docId` sequences for ten
hand-derived golden queries. The proof works because five mechanisms are in place:

1. A frozen contract (`docs/tool-contract.md`) with exact regexes, constants and tie-break rules.
2. Expectations derived by hand from the contract, never captured from either implementation.
3. A differential tokenizer fixture of 200 strings.
4. A parity runner that executes both CLIs and compares identifiers, plus a score tolerance.
5. A `contractVersion` gate in four places, so a half-applied contract change cannot pass as a ranking test.

The demo is deliberately RAG-specific. The runner hardcodes two CLIs, `docId`, `k` and the shape of the
retrieval payload. The pattern is general; the code is not.

## 2. Problem

Teams that ship the same behavior in more than one language have three bad options today:

| Option | Why it fails |
|---|---|
| Write tests twice, once per language | The two suites drift; the tests encode each author's understanding, not the spec |
| Capture one implementation's output as the expected value | Proves mutual agreement, including on shared bugs; circular by construction |
| Build a bespoke conformance harness | Expensive, rarely reusable, and usually abandoned after the first contract change |

The failure mode is silent. A tokenizer difference, a locale-sensitive lowercase, a rounding rule or a
tie-break order does not throw. It returns a slightly different answer, in one language, for some inputs.
The demo exists because that failure mode is expensive and invisible.

AI-generated ports make it worse. An agent can produce a second implementation in hours; it can also
reproduce a plausible misunderstanding in a second language, with tests that pass because the tests were
generated from the same misunderstanding.

The harness's answer is not to put a model in the comparison. It is to make the comparison independent of
the model: the contract is the oracle, the comparator is deterministic, and an LLM may write a worker or
propose a case without ever deciding equality. See [`docs/llm-role.md`](llm-role.md).

## 3. Audience

| Audience | What they need |
|---|---|
| Platform teams with 2+ SDKs | A repeatable way to prove parity after every contract change |
| MCP server authors | Parity between a Python reference server and a TypeScript/.NET port |
| OSS maintainers | A conformance suite they can publish and let contributors run |
| Consultancies | A fixed-scope audit artifact: contract, vectors, report, CI patch |
| AI-assisted port teams | A way to prove the generated port matches the reference, not just compiles |

## 4. Why now

- **AI increases the number of ports.** The cost of producing a second implementation fell; the cost of
  proving it correct did not.
- **MCP multiplies language surfaces.** A tool surface is now expected in Python, TypeScript, .NET and more.
- **Existing tools stop at API schemas.** Pact, Specmatic and similar tools validate request/response
  contracts. They do not compare algorithmic outputs such as tokenization, ranking or scoring.
- **The demo is already a credible reference.** The pattern is proven; the missing piece is a generic,
  installable tool with a report a CI can consume.

## 5. Success criteria (v0.1)

A stranger can, in under 30 minutes and with no paid dependency:

1. Install the CLI.
2. Run `parity init` and get a contract, two workers and three cases.
3. Run `parity run` and see a green report.
4. Change one constant in one worker and watch `parity run` fail, naming the case and the field.
5. Add a third worker in a language the harness does not import.
6. Wire the command into CI in under ten lines.

The harness is successful when the failure in step 4 is **boring** — predictable, fast and readable.

## 6. Non-goals

- A hosted SaaS, dashboard or UI in v0.1.
- Generating expectations from an implementation by default.
- Semantic comparison, LLM-as-judge or "fuzzy" equality.
- Performance benchmarking or load testing.
- Replacing unit tests, Pact, Specmatic or a contract broker.
- Running untrusted code on our infrastructure.
- A paid tier or a sales motion in V1. The first version is open source, MIT and free; adoption signals
  decide whether there is a V2.

## 7. Constraints

- **Cost:** zero. No paid dependency, no cloud account, no secret required to build or run.
- **Platforms:** Windows and Linux first; macOS via CI later.
- **Languages in v0.1:** Python 3.12, Node 22 and .NET 10 as workers. The harness itself is Python.
- **License:** MIT.
- **Formats:** plain YAML/JSON config; JUnit XML, SARIF and JSON reports.
- **Repository:** documentation first. No production code ships until the relevant spec is approved and its
  blocking questions are closed. The rule is per spec, not a one-time phase.

## 8. Assumptions

- A process boundary is an acceptable integration surface for v0.1. In-process bindings are faster but
  language-specific and defeat the purpose.
- A contract can be expressed as a versioned document plus a case file. If a domain needs code to describe
  its contract, that code belongs in the worker, not in the harness.
- Users will accept writing cases by hand if `init` scaffolds them and the report explains failures well.

## 9. Open questions

| Question | Why it matters | Owner | Status |
|---|---|---|---|
| Is the unit a worker process or an in-process adapter? | Determines the protocol and the performance ceiling | architect | proposed: process (ADR-0002) |
| Hand-derived only, or also a labeled `reference` mode? | Affects trust and adoption | architect | proposed: both, hand-derived default (ADR-0003) |
| Is MCP a v0.1 transport or a v0.2 transport? | Scope | architect | proposed: v0.2 |
| Does the CLI ship as a Python package only? | Distribution | architect | proposed: yes for v0.1 |
| How do we compare unordered sets without hiding duplicates? | Comparator semantics | conformance engineer | open |
| What is the trust model for `parity.yaml`? | Running a worker executes code | architect | open |

## 10. Decision log

| Date | Decision | Reason |
|---|---|---|
| 2026-11-21 | Start as documentation-only, reference the demo | Avoid copying RAG assumptions into a generic tool |
| 2026-11-21 | Name `parity-harness`, CLI `parity` | Descriptive; `parity` is taken on PyPI, so the package is `parity-harness` |
