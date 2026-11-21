# Constitution — parity-harness

This document records the non-negotiables. A change that violates an article is not a feature; it is a
different project. Amendments require an ADR and an explicit owner decision.

## Article 1 — The contract is the source of truth

The contract document is written before the implementations and is external to all of them. If an
implementation disagrees with the contract, the implementation is wrong. The harness never reads an
implementation to decide what "correct" means.

**Consequence:** a contract change is a breaking change. It bumps `contractVersion`, updates the document
first, and then updates the cases. A half-applied change must fail before any comparison runs.

## Article 2 — Expectations are derived, not captured

An expectation is written from the contract, by a human, before or independently of the implementations.
Capturing one implementation's output as the expected value proves mutual agreement, including on shared
bugs. It is circular and forbidden as the default.

**Exception:** a `reference` mode may generate candidate expectations for coverage. It is labeled in the
case file, never the default, and every generated case requires human review before it is committed.

## Article 3 — Compare identifiers before floats

Rankings are compared as ordered identifiers (`docId`, `chunkId`, `caseId`). Floats are compared only with an
explicit tolerance, or only for ordering. Two `ln` implementations may differ in the last bits; that is not
a bug.

**Consequence:** every case declares its comparator. There is no implicit float equality.

## Article 4 — A harness that cannot fail is not a harness

Every comparator ships with a mutant test: mutate the contract, a constant or a worker's output, and prove
the harness reports a failure. A comparator without a mutant test is not done.

**Consequence:** "all cases passed" is only evidence if the suite has been shown to fail on a known
divergence.

## Article 5 — Language-agnostic by process, not by binding

The only integration surface is the worker protocol. The harness does not import a worker, link against it,
or know its language. A worker can be a Python script, a Node process, a .NET binary or a shell command.

**Consequence:** in-process adapters are out of scope for v0.1. Performance is secondary to portability.

## Article 6 — Determinism in the comparison core

Given the same config, the same cases and the same worker outputs, the harness produces the same report.
No clock, no random order, no network, no hidden state in the comparison core.

**Consequence:** workers may be non-deterministic, but the harness must expose that as a failure (or a
declared `nondeterministic` case), never hide it.

## Article 7 — Evidence over adjectives

Every claim in the repository is checkable: `path:line` for code, command plus output for behavior, test
name plus result for tests. A claim that cannot be checked is marked **Unverified** or deleted.

**Consequence:** the README cannot say "fast" without a number; it cannot say "works" without a command.

## Article 8 — No overclaim

Parity proves agreement with a frozen contract, not correctness. A suite can be green and the contract can
be wrong. Every public surface says this, in plain language.

**Consequence:** the report distinguishes "matched", "diverged" and "not proven". There is no "certified
correct" status.

## Article 9 — Open formats, no lock-in

Configuration is plain YAML or JSON. Reports are open formats: JSON, JUnit XML, SARIF. There is no proprietary
broker, no required cloud service, and no vendor-specific annotation in the core.

**Consequence:** a user can replace the harness without rewriting their cases.

## Article 10 — Running a worker is executing code

A `parity.yaml` can name an arbitrary command. The harness treats that as a trust boundary: it does not
auto-run configs from untrusted repositories, it prints the command before running it, and it kills the
process tree on timeout.

**Consequence:** the default is "ask before running a new worker"; `--yes` exists for CI, not for strangers.

## Article 11 — Documentation precedes code

No production code ships until the relevant spec is approved and its blocking questions are closed. This
applies to every spec, not only the first one. A spike may exist to answer a question, but it is not merged
as production code and it never becomes the source of truth.

**Consequence:** the gate moves with the spec. When SPEC-001 closes, SPEC-002 inherits it. A change without
an approved spec is an issue or a draft, not a merge.

## Amendment process

1. Write an ADR with context, decision, alternatives and consequences.
2. Update this document in the same change.
3. Bump the spec version if an acceptance criterion changes.
4. Record the approval in `specs/README.md`.

---

*Ratified: 2026-11-21. Next review: at the approval of the next spec.*
