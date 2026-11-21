# ADR 0001 — Documentation first, reference the demo

- **Status:** Accepted
- **Date:** 2026-11-21
- **Deciders:** repo owner
- **Contract impact:** defines the v0.0 scope and the relationship with `mcp-rag-showcase`

## Context

The reference demo proves the pattern end to end: one contract, two implementations, hand-derived golden
vectors, a parity runner, a version gate and CI. It is also deliberately RAG-specific. Its runner hardcodes
two CLIs, `docId`, `k` and the retrieval payload.

The obvious move is to extract the runner into a generic CLI immediately. That move has a predictable
failure mode: the first version of the "generic" tool inherits the demo's assumptions, and every later
abstraction is a patch over them. The repository would look productive and be harder to redesign.

There is a second constraint: the operator wants to test the idea in public, collect issues and build a
technical profile. A repository with a half-generic CLI and no agreed contract is a worse artifact than a
repository with a sharp spec and no code.

## Decision

1. **Documentation precedes code, for every spec.** No production code until the relevant spec is approved
   and its blocking questions are closed. SPEC-001 is the current gate, not a permanent exception.
2. **The demo is referenced, not copied.** Links point to
   `https://github.com/Steinantonio/mcp-rag-showcase` and to specific paths. The harness does not vendor the
   demo's code.
3. **The spec is written against the generic problem**, not against the demo's file layout. The demo is
   evidence, not a template.
4. **Code starts with the smallest falsifiable slice**: config, cases, supervisor, two workers, one
   comparator, one report. The rest is added only when a case demands it.

## Consequences

**Good**

- The generic contract is designed before it is constrained by code.
- A reviewer can evaluate the idea in 30 minutes without installing anything.
- The repository is a credible artifact for hiring and for issue-driven feedback.
- The demo remains the reference implementation; its ADRs are evidence, not dependencies.

**Bad**

- There is no runnable demo at v0.0. Adoption depends on the spec being convincing.
- Documentation can drift from reality once code starts; the traceability matrix and the evidence log are
  the mitigation.
- The operator may lose momentum waiting for approval. The mitigation is a short P0 (2–3 days) and a
  public issue for each open question.

## Alternatives rejected

| Alternative | Why rejected |
|---|---|
| Extract the runner immediately | Bakes RAG assumptions into the generic tool; every later abstraction is a patch |
| Fork the demo and rename it | Produces a second RAG repo, not a harness; duplicates maintenance |
| Build the hosted SaaS first | No demand evidence; the MCP monetization data is weak (see `docs/risks.md`) |
| Write code and docs in parallel | The code becomes the source of truth; the spec becomes descriptive |

## Follow-up

- SPEC-001 approval is the gate to P1.
- The first code commit must cite the acceptance criterion it satisfies.
- The README status table is updated in the same commit that changes the phase.
