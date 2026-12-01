# Glossary

One term, one meaning. If a document uses a word differently, the document is wrong.

| Term | Meaning |
|---|---|
| **Contract** | The versioned document that defines behavior independently of any implementation. External to all workers. |
| **Contract version** | Integer that identifies a breaking change in the contract. Declared in the config and by every worker; a mismatch fails before any case runs. |
| **Schema version** | Integer that identifies the format of `parity.yaml` or `cases.json`. Independent of the contract version. |
| **Worker** | A long-lived process that implements the worker protocol and executes cases. Can be written in any language. |
| **Worker protocol** | NDJSON over stdin/stdout with `describe` and `run`. The only integration surface. |
| **`describe`** | Worker operation that returns `name`, `contractVersion` and `capabilities`. |
| **`run`** | Worker operation that receives one case and returns one output or one typed error. |
| **Case** | One input, one expected output (or expectation), one comparator, one id. |
| **Expectation** | The value a case expects. Derived from the contract; never captured from an implementation by default. |
| **Hand-derived** | Expectation written by a human from the contract, before or independently of the implementations. The default. |
| **Reference expectation** | Expectation generated from a reference implementation. Labeled `source: reference`, requires `reviewedBy`, never the default. |
| **LLM expectation** | Expectation proposed by a language model. Labeled `source: llm`, requires `reviewedBy`, never the default. |
| **Comparator** | The rule that decides whether two outputs match. V1: `ids`, `exact`, `json-subset`, `tolerance`; `unordered-set` is later. |
| **Tolerance** | Maximum numeric difference accepted by the `tolerance` comparator. Per case, never global. |
| **Parity** | Agreement between implementations on the same cases. Not correctness. |
| **Ordering parity** | Same identifiers in the same order. The default claim for rankings. |
| **Arithmetic parity** | Same numbers within a tolerance. A secondary claim, only when the case asks for it. |
| **Drift** | A change in one implementation that is not reflected in the other, or in the contract. |
| **Mutant** | A controlled change to a worker or to a comparison that must make the suite fail. Proves the harness can detect drift. |
| **Gate** | A check that runs before cases. The version gate is the only v0.1 gate. |
| **Mask** | An explicit list of volatile fields (timestamps, IDs, durations) ignored during comparison. Labeled, never silent. |
| **Selftest** | Known fixtures that prove the harness detects pass, fail, mutant, timeout, protocol and version outcomes. |
| **Invariant** | A condition the harness must never violate; see `docs/robustness.md`. |
| **Wave** | A delivery unit with scope, exit criterion and evidence; see `docs/waves.md`. |
| **Report** | The structured result of a run: text, JSON, JUnit XML or SARIF. |
| **Divergence** | A case where a worker's output does not match the expectation or another worker. |
| **Worker error** | A worker failed to start, crashed, timed out or violated the protocol. Not a divergence. |
| **Protocol error** | Invalid JSON, wrong id, out-of-order response or non-protocol stdout. Exit code `2`. |
| **Trust boundary** | The point where a `parity.yaml` command starts running code. `run`, `gate` and `mutant` print each worker's command, cwd and resolved executable first, and need an interactive confirmation or `--yes`. See constitution art. 10 and `docs/robustness.md` I-07. |
| **Error case** | A case with `compare: exact` and `path: error.code`. It expects a typed worker error (`ok: false`); only `error.code` is compared, and a worker that answers `ok: true` diverges. See `docs/comparators.md` §6. |
| **Negative control** | A deliberately wrong expectation that must fail. Proves the suite is not vacuous. |
| **Conformance** | Agreement with a contract. The harness's claim. |
| **Correctness** | Agreement with reality. The harness does not claim it. |
| **Reference implementation** | The demo (`mcp-rag-showcase`). Evidence of the pattern, not a dependency. |
| **LLM worker** | A worker whose implementation calls a language model. Its output may vary between runs; parity is statistical, not exact. |
| **Statistical parity** | Agreement across N runs using aggregate comparators (`set`, `distribution`, `invariant`). A weaker claim than exact parity, and it must be labeled as such. |
| **AI-DLS** | AI-Driven Life Cycle, as used in this repository: every artifact is written for humans and agents, every claim has evidence, and decisions are recorded before code. If the reader meant AWS AI-DLC, the artifact chain is the same. |
| **SDD** | Spec-Driven Development: brief → constitution → spec → plan → tasks → evidence. |
