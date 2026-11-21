# Research 0001 — Audit of the reference harness

- **Status:** complete
- **Owner:** architect + conformance engineer
- **Reference:** [mcp-rag-showcase](https://github.com/Steinantonio/mcp-rag-showcase)
- **Last updated:** 2026-11-21

## 1. What the demo actually proves

The demo implements one retrieval contract twice (Python and C#) and checks the same ten queries against
both. It proves four things, in this order:

| Claim | Mechanism | Where |
|---|---|---|
| The contract is detailed enough to be implemented without discretion | Frozen contract document | `docs/tool-contract.md:1-262` |
| The expectations come from the contract, not from an implementation | Hand-derived golden vectors | `corpus/golden/queries.json:1-85` |
| The tokenizers do not drift | 200-string differential fixture | `tests/fixtures/tokenizer_cases.json`, `scripts/gen_tokenizer_fixture.py:10-119` |
| The engines rank the same documents | Parity runner over both CLIs | `tests/conformance/parity_runner.py:47-98` |
| The MCP surfaces return the same citations | HTTP smoke against both servers | `scripts/smoke.ps1:83-98` |
| A half-applied contract change cannot pass | Four-place `contractVersion` gate | `tests/conformance/test_contract_version.py:16-38` |
| The core stays pure | `import-linter` + `NetArchTest` | `tests/arch/test_boundaries.py`, `tests/Mcp.Rag.Dotnet.Tests/ArchitectureTests.cs` |
| The proof survives a clean clone and containers | Five CI jobs | `.github/workflows/ci.yml:11-111` |

## 2. The seven mechanisms worth extracting

### 2.1 Frozen contract

`docs/tool-contract.md` is the single source of truth. It specifies the corpus format, chunking (1200 chars,
H2 boundaries), tokenization (`[^\p{L}\p{N}]+`, invariant lowercase, no stemming), BM25 constants (`k1=1.2`,
`b=0.75`), total ordering (`score desc, docId asc, chunkId asc`), tool schemas, error codes, conformance
rules and versioning (`docs/tool-contract.md:59-95`, `:229-262`).

The important property is not length. It is **no discretionary choices**: two implementers cannot disagree
about what "lowercase" or "token" means without contradicting the document.

### 2.2 Hand-derived golden vectors

`corpus/golden/queries.json` contains ten cases, each with a `note` explaining why the expectation is what
it is. The set is deliberately ugly:

- three chunks of the same document (`rotate-api-key`);
- a case where a changelog ranks second for a defensible lexical reason (`leaked-key-revocation`);
- a rare term where IDF carries the ranking (`egress-rules`);
- a deliberate miss with `expectDocIds: []` and `expectGrounded: false` (`no-match`);
- repeated tokens that must count repeatedly (`repeated-token`).

The `derivation` field states the rule: expectations are derived from the documents and the contract, never
captured from an implementation (`corpus/golden/queries.json:3`).

### 2.3 Tokenizer differential

`scripts/gen_tokenizer_fixture.py` writes 200 input strings; both implementations compute their own token
lists and the C# test asserts exact equality (`tests/Mcp.Rag.Dotnet.Tests/TokenizerDifferentialTests.cs`).
The fixture is inputs only — no captured output — which keeps the test non-circular.

This is the cheapest guard against the most likely drift vector: a regex or lowercase difference that is
internally consistent and therefore invisible to a ranking test.

### 2.4 Parity runner

`tests/conformance/parity_runner.py` spawns both CLIs (`:19-44`), compares `docId` sequences (`:62-68`),
then compares scores with `SCORE_TOLERANCE = 1e-4` (`:16`, `:70-84`), then checks the sequence against the
hand-derived expectation (`:86-89`). It fails fast and names the case.

The ordering of checks matters: first two implementations against each other, then against the spec. A
divergence between implementations is a different diagnosis from a divergence between an implementation and
the spec.

### 2.5 MCP smoke

`scripts/smoke.ps1` speaks MCP over streamable HTTP, calls `search` on both servers, and compares citation
lists (`:83-98`). This proves the adapter layer, not just the core: a server can wrap the right engine and
still serialize the wrong field.

### 2.6 Version gate

`tests/conformance/test_contract_version.py` reads the version from four places — Python package, golden
JSON, C# `Contract.cs`, OpenAPI YAML — and fails if any differs (`:16-38`). This runs before any ranking
test, so a half-applied contract change cannot masquerade as a ranking regression.

### 2.7 Architecture tests

`import-linter` and `NetArchTest` enforce that the core has no framework, HTTP, MCP or filesystem
dependencies. This is what makes the core portable enough to be reimplemented; without it, the "pure core"
claim is a convention.

## 3. What is generic, and what is RAG-specific

| Artifact | Generic idea | RAG-specific coupling |
|---|---|---|
| `docs/tool-contract.md` | Versioned contract with no discretionary choices | Corpus format, chunking, BM25 |
| `corpus/golden/queries.json` | Hand-derived expectations + notes | `expectDocIds`, `expectGrounded`, `k` |
| `tests/fixtures/tokenizer_cases.json` | Differential fixture, inputs only | Python-generated fixture |
| `tests/conformance/parity_runner.py` | Same cases, both implementations, identifiers first, tolerance second | Hardcoded CLIs, `docId`, `score`, `k` |
| `scripts/smoke.ps1` | Adapter-level parity over a protocol | Hardcoded `search`, `citation` |
| `test_contract_version.py` | Gate before comparison | Hardcoded four paths |
| Arch tests | Core purity | Language-specific rules |

The pattern is generic. The runner is a 100-line script with RAG assumptions baked into six places.

## 4. What the harness must replace

| Current | Generic harness | Why |
|---|---|---|
| Two hardcoded CLIs | `workers[]` with `command` argv | Any language, any entry point |
| `docId`/`score` hardcoded | Case `op` + comparator | Output shape is domain-specific |
| `k` hardcoded | Opaque JSON `input` | The harness does not interpret the domain |
| `expectDocIds` | `expected` + `compare: ids` | One schema, many domains |
| `SCORE_TOLERANCE` constant | Per-case `tolerance` | Different domains, different precision |
| Text-only output | Text, JSON, JUnit, SARIF | CI consumption |
| No timeout | Supervisor with timeout + kill tree | A hung worker must not hang CI |
| No mutant | `parity mutant` | A green suite must be falsifiable |
| Python-only fixture generator | Language-agnostic fixture | The harness cannot import a worker |
| No schema version | `schemaVersion` + `contractVersion` | Config and contract evolve separately |
| No plugin surface | Plugin API (SPEC-003) | Third-party comparators/reporters |

## 5. Lessons that must survive

1. **Hand-derived is the default.** It is slower, but it is the only way to avoid circularity.
2. **Ordering is not arithmetic.** The ADR-0002 amendment records that changing `k1` from 1.2 to 2.0 moved
   every score by up to 70% and kept the same `docId` sequence (`docs/adr/0002-parity-contract.md:76-86`).
   The harness must catch score drift even when ranking is unchanged.
3. **Loose comparators are honest.** `answer` compares `grounded` and `citations`, not prose, because
   sentence splitting is legitimately library-dependent (`docs/tool-contract.md:216-218`). The harness needs
   `json-subset` and per-field comparison, not a single "equal" button.
4. **Ugly cases are the point.** A suite of happy paths proves nothing. The zero-match and repeated-token
   cases are what make the demo credible.
5. **The version gate runs first.** A mismatch is a configuration error, not a ranking regression.
6. **The corpus is a ruler.** Adding a document shifts `N` and `avgdl` and invalidates every score. The
   harness must make the contract/case dependency explicit.

## 6. Lessons from outside the demo

| Source | Lesson | Tension with the demo |
|---|---|---|
| [Flagsman](https://flagsman.com/blog/cross-language-conformance-testing) | Generates the corpus from the backend engine; "right by construction" | Stronger for coverage, weaker for spec conformance; the harness should support both, labeled |
| [Ably](https://ably.com/blog/universal-test-suite-for-ably-sdks) | LLM-translated portable test specs; 16 genuine nonconformities found in TypeScript | Confirms the demand and the AI angle; also confirms tests need human review |
| [Conduit](https://github.com/ConduitIO/conduit/pull/2948) | Conformance runner + mutant plugins + parity matrix + release gate | Validates the mutant idea and the feature-manifest approach |
| [Glotto](https://glotto.dev/docs/sdk-generation-comparison/) | Cross-language contract tests + golden + drift gates | Validates the "same request, same value" comparator |
| [serify](https://github.com/chengxilo/serify) | Worker processes over NDJSON, byte-for-byte comparison | Closest existing shape; narrower domain (serialization) |
| [Specmatic](https://specmatic.io/) / [Pact](https://pact.io/) | Spec-as-contract and consumer-driven contracts | They validate API schemas, not algorithmic outputs |

The niche is real but narrow: teams with 2+ implementations of the *same algorithm*, not just the same API
schema. That is the wedge.

## 7. Effort estimate to reach v0.1

| Component | Estimate | Notes |
|---|---|---|
| Config + cases + validation | 1.5 days | Strict schema; unknown keys fail |
| Worker supervisor + protocol | 2 days | Spawn, NDJSON, order, timeout, kill tree |
| Comparators (5) | 1.5 days | Each with a mutant fixture |
| Reports (text, JSON, JUnit, SARIF) | 1.5 days | JUnit/SARIF need schema validation |
| Gate + mutant | 1 day | Mutant is a first-class command |
| `init` + `doctor` | 1 day | Scaffold must run out of the box |
| Demo workers (Python + Node) | 1 day | Non-RAG, to prove generality |
| Tests + CI matrix | 2 days | Windows + Linux |
| **Total** | **~11.5 days** | One focused developer; demo-grade can ship in ~7 |

## 8. What not to copy

- The BM25, chunking and corpus rules. They are the demo's domain, not the harness's.
- The hardcoded CLI invocations. They are the coupling the harness exists to remove.
- The four-place version check. The generic harness discovers versions via `describe`.
- The assumption that a single `docId` sequence is the only comparison. The harness needs a comparator
  registry.
- The assumption that one corpus is the only input. Cases are opaque JSON.

## 9. Open questions

| Question | Why it matters |
|---|---|
| Does the harness ship a RAG example or stay domain-neutral? | A domain example helps adoption; it also risks looking like a RAG tool |
| Should `parity record` exist in v0.1? | It is the most requested convenience and the most dangerous default |
| How much of the demo's ADR-0002 philosophy is enforceable by config? | `source: hand` can be required, but cannot be verified |
