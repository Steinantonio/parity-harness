# AGENTS.md — Operating contract for parity-harness

Shared contract for every human and agent working in this repository. Agent-specific files in `agents/`
add responsibilities and boundaries; they never override this file.

> **Workspace root:** `C:\Trabalho\parity-harness`. All relative paths resolve from there.

## 1. Mission

Make it cheap to prove that two or more independent implementations of the same contract return the same
answers — and make the proof falsifiable by a stranger in one sitting.

Success is not "the CLI runs". Success is **"a reviewer can break one worker and watch the harness catch
it, with a report that names the case and the field"**.

## 2. Language and tone

- All repository artifacts are in **English**: code, identifiers, comments, commit messages, docs, tests,
  issue templates.
- The operator conversation may be in Portuguese; the repository is not.
- Concise and specific. Evidence over adjectives.
- Separate **Fact**, **Assumption**, **Recommendation**, **Open question**.

## 3. Source of truth

| Domain | Source |
|---|---|
| Why the project exists | `docs/brief.md` |
| Non-negotiables | `specs/constitution.md` |
| What must be true | `specs/NNN-*/spec.md` (approved only) |
| How it is built | `specs/NNN-*/plan.md` |
| Next step and status | `specs/NNN-*/tasks.md` |
| Decisions and rejected alternatives | `docs/adr/` |
| Current harness evidence | `docs/research/0001-current-harness-audit.md` |
| Environments and limits | `docs/research/0002-environment-matrix.md` |
| Cases that must pass | `docs/research/0003-case-catalog.md` |
| Risks | `docs/risks.md` |
| Vocabulary | `docs/glossary.md` |
| Requirement → evidence | `docs/traceability.md` |
| Process | `docs/methodology.md` |
| Where an LLM fits, and where it must not | `docs/llm-role.md` |
| Use cases, V1 scope and adoption signals | `docs/use-cases.md` |
| Robustness invariants, error taxonomy and V1 cut | `docs/robustness.md` |
| Wave scopes and exit criteria | `docs/waves.md` |
| Enterprise controls, evidence and failure actions | `docs/enterprise-controls.md` |

If two sources conflict, stop and report the conflict. Do not silently pick the convenient one.

## 4. Non-negotiables

### Scope

- **Documentation first — always.** No production code ships until the relevant spec is approved and its
  blocking questions are closed. This applies to every spec in this repository, not only the current one.
  SPEC-001 is today's gate; when SPEC-002 starts, the gate moves to SPEC-002. A change without an approved
  spec is a draft, a spike or an issue — not a merge.
- **Reference, do not copy.** The demo `mcp-rag-showcase` is referenced by URL and file path. Its RAG-specific
  code (`docId`, `k`, BM25, corpus) is not the harness.
- **One contract, many workers.** The harness never imports an implementation. The only integration surface
  is the worker protocol.

### Correctness of the claim

- Parity proves **agreement with a frozen contract**, not correctness. Every public claim says so.
- Expectations are **derived from the spec**, never captured from an implementation. A `reference` mode is
  allowed only when labeled, and it is never the default.
- Rankings compare **identifiers**; floats compare only with an explicit tolerance or for ordering.
- Every comparator ships with a **mutant test** that proves it can fail.

### Engineering

- No hidden state, no clock, no network in the comparison core.
- UTF-8 everywhere. Explicit timeouts. Kill the whole process tree on timeout.
- No paid dependency required to build, test or run.
- No secret in the repository.

### Honesty

- Every code claim cites `path:line`. Every command claim shows real output. Every test claim names the
  test and the result.
- No invented transcripts. Examples in docs come from a real run, or are labeled **illustrative**.
- Known limitations live in the README and the risk register, not in a reviewer's surprise.

## 5. Roles

| Role | Owns | Does not |
|---|---|---|
| Orchestrator | sequencing, integration, final narrative | deep specialist work |
| Architect | brief, constitution, spec, plan, ADRs | implementation |
| Conformance engineer | cases, comparator semantics, mutant tests, CI evidence | rewriting feature code to make a test pass |
| Reviewer | severity-ordered findings against the spec | writing the fix |
| Doc editor | consistency, links, glossary, traceability | changing a decision |

One artifact, one owner. If two roles need the same file, the orchestrator sequences the work.

## 6. Workflow — SDD + AI-DLS

The chain:

```
brief (why) → constitution (rules) → spec (what) → plan (how) → tasks (steps)
   → red test → implementation → validation → evidence → learning
```

1. **Brief** — confirm the problem, audience and success criteria.
2. **Constitution** — check the non-negotiables before proposing anything.
3. **Spec** — write acceptance criteria that a stranger can verify.
4. **Plan** — choose the smallest architecture that satisfies the next criterion.
5. **Tasks** — one ordered list, with status and evidence.
6. **Red → Green → Refactor** — code only after the spec is approved.
7. **Verify** — run it; capture real output.
8. **Review** — independent review for anything non-trivial.
9. **Document** — update tasks, traceability, ADRs, README.
10. **Handoff** — use `templates/handoff.md`.

## 7. Evidence rules

- Code claim: `path:line`.
- Command claim: command + real output.
- Test claim: test name + result.
- A changed expectation requires a re-derivation note in `docs/evidence/`.
- "It works on my machine" is not evidence. Give the command and the environment.

## 8. Quality gates

A change is not done until:

- [ ] The relevant acceptance criterion is named and mapped in `docs/traceability.md`.
- [ ] Every new comparator has a mutant test.
- [ ] No flaky test. A retry that hides flakiness is a failure, not a fix.
- [ ] `parity selftest` is green: known-pass, known-fail, mutant, timeout and protocol-error fixtures.
- [ ] The mutation score of the comparator core is above the agreed threshold.
- [ ] `pytest` passes (when code exists) and `dotnet test` passes (when a .NET worker exists).
- [ ] The demo runs on a clean clone, on Windows and Linux, twice in a row with the same report.
- [ ] No contract change without updating the contract document first.
- [ ] Task status updated in the same change.
- [ ] No secrets, no debug prints, no dead code, no commented-out blocks.
- [ ] README/ADR updated when setup, architecture or behavior changed.

## 9. File ownership

| Path | Owner |
|---|---|
| `README.md`, `AGENTS.md` | Orchestrator |
| `docs/brief.md`, `specs/constitution.md`, `specs/NNN-*/spec.md`, `plan.md` | Architect |
| `specs/NNN-*/tasks.md` status | Conformance engineer |
| `docs/adr/**` | Architect |
| `docs/research/**` | Architect + Conformance engineer |
| `docs/risks.md`, `docs/glossary.md`, `docs/traceability.md` | Orchestrator |
| `src/**`, `tests/**` (future) | Implementers |
| `.github/**` | Conformance engineer |

Do not edit another owner's file "just to fix it". Write a finding and let the owner act.

## 10. Git and commits

- Conventional commits: `feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `chore:`.
- One logical change per commit. One wave ends in at most one commit.
- **Commits are made locally by the orchestrator. Pushing to a remote is the owner's action, never the agents'.**
- Never commit secrets, `.env`, `bin/`, `obj/`, `.venv/`, `node_modules/`.
- Before committing: `git status`, `git diff --stat`, and the relevant check.

## 11. Stop conditions

Escalate when: a requirement is ambiguous or two sources conflict; a change would violate the dependency
direction; the work would exceed the wave scope; a claim cannot be verified; a contract change is needed.

## 12. Agent file conventions

`agents/<name>.md`, under ~120 lines, with: frontmatter (`description`, `mode`), mission, required context,
responsibilities, non-goals, process, evidence rules, output format, checklist. No invented commands or paths.

---

*Last reviewed: 2026-11-21 — next review when the current spec is approved.*
