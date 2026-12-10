# Risk register

- **Status:** living document
- **Owner:** orchestrator
- **Last updated:** 2026-11-30

Scoring: **L** = likelihood (1 low, 3 high), **I** = impact (1 low, 3 high). A risk with L×I ≥ 6 needs a
named mitigation and a trigger.

| ID | Risk | L | I | Mitigation | Trigger | Owner |
|---|---|---|---|---|---|---|
| R-01 | **False confidence**: a green suite is read as "correct" | 3 | 3 | README and report distinguish "matched" from "proven"; contract is external; negative controls | A user says "certified" | architect |
| R-02 | **Unicode/locale flakiness**: passes on one machine, fails on another | 3 | 3 | NFC default; UTF-8 on the wire both directions; the worker proves its own decoding (ADR-0005); tr-TR, `ß`, emoji and combining-mark cases; Windows + Linux CI | A case fails only on one OS | conformance engineer |
| R-03 | **Float drift**: ranking unchanged, arithmetic changed | 2 | 2 | Ordering-only default; `tolerance` per case; mutant for the tolerance comparator | A constant change passes silently | conformance engineer |
| R-04 | **Process hangs or zombies** | 2 | 3 | Timeout; Windows Job Object (kill-on-close) and POSIX process-group kill (POSIX unverified until the first Linux CI run); `close()` never blocks on an orphan pipe; a fatal worker failure restarts the worker, at most 3 per run; bounded stderr tail; `worker-timeout` case | CI hangs > timeout + 2 s | conformance engineer |
| R-05 | **Scope creep**: N languages × M transports before the core is boring | 3 | 3 | v0.1 = stdio + Python/Node; HTTP/MCP only in SPEC-002 | A PR adds a transport before AC-001-12 | architect |
| R-06 | **Security/trust**: `parity.yaml` runs arbitrary commands | 2 | 3 | `run`, `gate` and `mutant` print each worker's id, argv, cwd, resolved executable and env overrides before spawning; interactive confirmation, otherwise `E_CONFIG` (exit `2`) unless `--yes` (implemented 2026-11-30, `tests/test_cli.py`); `doctor --config` resolves executables without spawning; the executable is resolved from the worker cwd or worker `PATH`, never the harness cwd (`tests/test_supervisor.py`); no auto-run from untrusted repositories is a policy, not enforced by code | A config from a stranger is executed; a CI job runs without `--yes` | architect |
| R-07 | **Adoption**: "another test framework" | 3 | 3 | One-command demo; JUnit/SARIF; integrate, do not replace; five-minute path | 10 conversations, 0 installs | orchestrator |
| R-08 | **Maintenance**: every language/toolchain combination | 2 | 3 | Small core; worker protocol; plugin API later; no vendored SDKs | A bug requires a language-specific patch | architect |
| R-09 | **Naming/positioning**: confused with Pact/Specmatic/serify | 2 | 2 | "Algorithmic parity, not API schema"; explicit related-work section | A reviewer asks "isn't this Pact?" | orchestrator |
| R-10 | **Hand-derived vectors are laborious** | 3 | 2 | `init` scaffolds; `note` required; `reference` mode labeled; review checklist | Cases are copied from output without review | conformance engineer |
| R-11 | **Windows encoding** (cp1252) | 3 | 2 | UTF-8 on the wire; prove the worker sets its own stdio encoding (negative control, ADR-0005); windows-latest job; BOM/CRLF fixtures. **Known false green until E-08 lands:** the supervisor injects `PYTHONUTF8`/`PYTHONIOENCODING`, so a worker that only passes because of the injection reports green (issue #1) | A case passes on Linux, fails on Windows; a worker passes in the harness and fails in its host application | conformance engineer |
| R-12 | **License/monetization conflict** | 1 | 2 | MIT core; commercial support/audit is separate; no open-core bait-and-switch | A paid feature is needed to run the demo | orchestrator |
| R-13 | **Platform risk** if published as a skill/MCP tool | 2 | 2 | Own repo + own CLI; marketplaces are distribution, not the product | A marketplace changes its payout rules | orchestrator |
| R-14 | **Liability** if used as an audit/certification | 2 | 3 | "Agreement, not correctness"; contract limits liability; no "certified" badge | A client asks for a guarantee | orchestrator |
| R-15 | **LLM worker is non-deterministic**: parity becomes statistical | 3 | 2 | v0.3 `nondeterministic` mode: `runs: N`, `set`/`distribution`/`invariant` comparators, explicit seed; report says "statistical parity" | A user asks to compare an LLM-backed implementation | architect |
| R-16 | **LLM as comparator/oracle**: destroys determinism and falsifiability | 2 | 3 | Constitution Article 6 + README; no model call in `compare.py`; a PR adding one is rejected | A proposal to use "LLM-as-judge" for equality | architect |
| R-17 | **AI-generated cases look plausible but encode the wrong expectation** | 3 | 3 | `source: llm`/`reference` + `reviewedBy`; hand-derived default; negative control per suite | A generated case is committed without review | conformance engineer |
| R-18 | **Harness flakiness**: a real divergence passes, or a match fails intermittently | 2 | 3 | Deterministic core; `parity selftest`; mutation score (gated 97.4% on `compare.py`, `docs/evidence/NFR-mutation.md`); no retries; Windows + Linux; repeated run (5-run local sample, 100 runs on CI pending, `docs/evidence/NFR-stability.md`) | A test fails on one OS or passes on retry | conformance engineer |
| R-19 | **False positive**: a match is reported as a divergence | 3 | 3 | Comparators, `mask`, NFC, property tests, `explain` | A user reports a false alarm | conformance engineer |
| R-20 | **False negative**: a divergence is reported as a match | 2 | 3 | Mutant per comparator, non-empty output, version check, no silent skip, waiver expiry | A real drift passes CI | conformance engineer |
| R-21 | **Wrong diagnosis**: a harness bug is shown as a divergence | 2 | 3 | Exit `4`, error taxonomy, report sections | A user blames the implementation for a harness bug | architect |

## Top three, in plain language

### R-01 — The green light problem

The harness can only prove that implementations agree with a contract. If the contract is wrong, the suite is
green and the product is wrong. Every surface says this. The report has three states — `matched`,
`diverged`, `not proven` — and no "correct" state.

### R-02 — The machine problem

Unicode is where "same input" stops being obvious. `I` lowercases to `i` in English and `ı` in Turkish;
`ß` does not become `ss`; an emoji is a surrogate pair; `é` can be one code point or two. The harness
normalizes NFC by default and tests the ugly cases on both OSes. It does not pretend the problem is solved.

### R-07 — The adoption problem

A tool that requires a new config, a new protocol and a new CI step has three adoption barriers. The
mitigation is not marketing; it is a five-minute demo, a JUnit report that fits the existing test UI, and a
worker example in a language the user already has. If the first ten conversations do not produce an install,
the problem is the onboarding, not the idea.

## Risk review cadence

- Every spec change re-reads this table.
- Every release closes or re-scores the risks it touched.
- A risk that materializes becomes an issue with the reproduction and the mitigation that failed.
