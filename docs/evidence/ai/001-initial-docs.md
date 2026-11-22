# AI evidence 001 — Initial documentation pass

- **Date:** 2026-11-21
- **Scope:** v0.0 documentation only
- **Agent:** orchestrator (primary session)

## What was produced

- `README.md`, `AGENTS.md`, `CONTRIBUTING.md`, `LICENSE`, `.gitignore`, `.gitattributes`.
- `docs/brief.md`, `docs/risks.md`, `docs/glossary.md`, `docs/roadmap.md`, `docs/traceability.md`,
  `docs/methodology.md`, `docs/comparators.md`.
- `docs/research/0001-current-harness-audit.md`, `0002-environment-matrix.md`, `0003-case-catalog.md`.
- `docs/adr/0001…0004`.
- `specs/constitution.md`, `specs/README.md`, `specs/001-harness-core/{spec,plan,tasks}.md`.
- `.github/ISSUE_TEMPLATE/{bug,case-proposal,config}.yml`, `templates/handoff.md`, `docs/evidence/README.md`.

## What was validated

- Every relative Markdown link resolves to an existing file (script over all `*.md`).
- No `TODO`, `TBD`, `lorem ipsum` or placeholder path remains.
- Every reference to the demo cites a real path in
  [mcp-rag-showcase](https://github.com/Steinantonio/mcp-rag-showcase): `docs/tool-contract.md`,
  `corpus/golden/queries.json`, `tests/conformance/parity_runner.py`, `scripts/smoke.ps1`,
  `tests/conformance/test_contract_version.py`, `tests/integration/test_determinism.py`.
- No code was copied from the demo; the repository is documentation-only.
- No claim of a run that did not happen. There is no runnable CLI yet, and the README says so.

## What was corrected

- A stray `docs/constitution.md?` line in `plan.md` was removed; the constitution lives in `specs/`.
- Nested code fences in `docs/evidence/README.md` were changed to a four-backtick outer fence.
- The `AI-DLS` acronym was defined explicitly, with a note that AWS `AI-DLC` maps to the same artifact chain.

## What was rejected

- Extracting the RAG parity runner into the new repo. It would bake `docId`, `k` and the two CLIs into the
  generic tool.
- Writing a runnable CLI before the spec is approved. It would make the code the source of truth.
- Inventing demo output for the README. There is no CLI, so there is no transcript.
- Claiming parity proves correctness. The constitution and the README state the opposite.

## Follow-up — same day

- Generalized the documentation-first gate from SPEC-001 to **every spec**: `AGENTS.md` §4,
  `specs/constitution.md` Article 11, `docs/brief.md` §7, ADR-0001 and `docs/roadmap.md`.
- Added `docs/llm-role.md` and linked it from `README.md`, `AGENTS.md`, `docs/methodology.md`,
  `docs/brief.md` and `docs/glossary.md`.
- Added risks R-15 (LLM worker non-determinism), R-16 (LLM as comparator/oracle) and R-17 (AI-generated
  cases).
- Extended the case `source` values to `hand | reference | llm`, with `reviewedBy` required for the last
  two, in ADR-0003, the plan and the case catalog.
- Added `docs/enterprise-controls.md`: control card, failure-mode table, workflow gates, buying criteria
  and a two-week pilot plan.
- Added `docs/use-cases.md`: eight use cases, the V1 slice, adoption signals and the launch checklist.
- Recorded the V1 positioning — MIT, free, no sales motion — in `docs/brief.md`, `docs/roadmap.md` and
  `docs/enterprise-controls.md`.
- Added `docs/research/0004-competitive-landscape.md`: direct competitors (`difftest`, `serify`), adjacent
  tools, standards suites, academic prior art, a comparison matrix and the “what we must not claim” table.
- Reframed “small CLI” as **“small surface, strong guarantees”**: README principle 6, use-cases §2,
  spec §6–7, methodology §6, AGENTS §8 and risk R-18. The V1 may carry more code, dependencies and tests
  if that buys determinism, a self-test and a mutation score.
- Registered the **robust V1** in `docs/robustness.md` (10 invariants, error taxonomy, self-proof, V1 cut)
  and the wave plan in `docs/waves.md` (Wave 0–6).
- Adjusted the V1 cut: `parity selftest`, library API, `mask`, JUnit/SARIF and exit code `4` are in;
  `unordered-set`, HTTP/MCP, plugin, `record` and parallel are out. Updated use-cases, roadmap, spec
  (AC-001-13…15), plan, tasks, traceability and risks R-19…R-21.

## Open

- SPEC-001 needs three external reviews and the closure of Q-01…Q-07 before P1.
- The GitHub remote does not exist yet; the repository is local until the owner pushes it.
