# Methodology — SDD + AI-DLS

This document explains how `parity-harness` is built, so the process can be audited the same way as the
code. It is deliberately small: a documentation-first repository does not need ceremonies.

> **Term note:** “AI-DLS” is used here as **AI-Driven Life Cycle**. If the reader meant AWS **AI-DLC**
> (AI-Driven Development Lifecycle), the artifact chain and the evidence rules are the same; only the name
> differs.

## 1. The chain

```
brief (why) → constitution (rules) → spec (what) → plan (how) → tasks (steps)
   → red test → implementation → validation → evidence → learning
```

| Artifact | Answers | Fails when missing |
|---|---|---|
| Brief | Why does this exist | The repo becomes code with no claim |
| Constitution | What is never negotiable | Every decision becomes a debate |
| Spec | What must be true | Two implementers invent two behaviors |
| Plan | How, in which order | Work happens in the wrong sequence and is redone |
| Tasks | What is the next step | Progress is invisible |
| Evidence | How do we know | Claims become adjectives |

## 2. What AI-DLS adds to SDD

SDD alone produces documents for humans. AI-DLS adds five rules:

1. **Documents are interfaces.** Every artifact is written to be consumed by a human *and* by an agent that
   will implement against it. Ambiguity is a bug, not a style choice.
2. **Evidence is a first-class artifact.** A claim without a command, a path or a test name is not accepted,
   regardless of who wrote it.
3. **Decisions are recorded before code.** An ADR is not a post-hoc explanation; it is the constraint the
   code must satisfy.
4. **The repository is the memory.** Session context is not a source of truth. If a decision matters, it
   lives in `docs/` or `specs/`, not in a chat.
5. **The model is a contributor, not the oracle.** An LLM may draft a spec, propose a case, write a worker
   or explain a report. It never decides equality. The oracle is the contract; the comparator is
   deterministic. See [`docs/llm-role.md`](llm-role.md).

## 3. Roles

| Role | Owns | Does not |
|---|---|---|
| Orchestrator | sequencing, integration, final narrative | deep specialist work |
| Architect | brief, constitution, spec, plan, ADRs | implementation |
| Conformance engineer | cases, comparator semantics, mutant tests, CI evidence | rewriting feature code to make a test pass |
| Reviewer | severity-ordered findings against the spec | writing the fix |
| Doc editor | consistency, links, glossary, traceability | changing a decision |

One artifact, one owner. The reviewer never edits the fix; the conformance engineer never rewrites the
feature.

## 4. The loop, per phase

1. **Spec** — approved, with ordered tasks.
2. **Brief** — scope, criteria, boundary, definition of done.
3. **Red** — write the failing check with the exact expected value from the criterion.
4. **Green** — the minimum implementation.
5. **Refactor** — clarity without behavior change.
6. **Verify** — run it; paste the real output.
7. **Review** — independent review for anything non-trivial.
8. **Integrate** — tasks, traceability, plan status, README/ADR if behavior changed.
9. **Commit** — one phase, one conventional commit.

## 5. Evidence protocol

- Code claim → `path:line`.
- Command claim → command plus real output.
- Test claim → test name plus result.
- Unverifiable claim → marked **Unverified** or deleted.
- AI-assisted change → `docs/evidence/ai/NNN-topic.md` with: prompt summary, what was validated, what was
  corrected, what was rejected.

The point is not bureaucracy. The repository's value proposition is *"the claim is checkable"*; a claim
cannot be checkable if its own construction is not.

## 6. Definition of done

A phase is done when:

- [ ] Every acceptance criterion in scope has an evidence file.
- [ ] Every new comparator has a mutant test.
- [ ] No flaky test. A test that fails intermittently is fixed or removed, never retried into green.
- [ ] `parity selftest` is green: known-pass, known-fail, mutant, timeout and protocol-error fixtures.
- [ ] The mutation score of the comparator core is above the agreed threshold.
- [ ] The demo runs on a clean clone, Windows and Linux, twice in a row with the same report.
- [ ] The README status table reflects the phase.
- [ ] The traceability matrix is updated.
- [ ] No known limitation is hidden; it is in the README or the risk register.

## 7. What this process deliberately does not do

- No story points, no velocity, no sprint ceremonies. A small tool does not need a backlog.
- No CI-gated spec linting. The specs are read by humans; a linter would enforce formatting, not meaning.
- No agent-to-agent chatter. Agents return handoffs to the orchestrator, which integrates.
- No retro documents. The evidence log and the ADRs are the retro.

## 8. Review cadence

- Every spec change re-reads the constitution and the risk register.
- Every release closes or re-scores the risks it touched.
- A decision that changes a public claim requires an ADR, not a README edit.
