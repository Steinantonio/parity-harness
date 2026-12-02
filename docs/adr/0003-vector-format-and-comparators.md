# ADR 0003 — Vector format and comparators

- **Status:** Accepted
- **Date:** 2026-11-21
- **Deciders:** repo owner
- **Contract impact:** defines the case schema and the comparison semantics

## Context

The demo's golden file is domain-shaped: `expectDocIds`, `expectGrounded`, `k`. A generic harness cannot
keep that shape. It also cannot use a single "deep equal" comparator, because different outputs need
different notions of equality:

- a token list must be exactly equal, including order;
- a ranking must be compared as ordered identifiers, not floats;
- a structured answer must be compared on selected fields, because prose and trace ids legitimately differ;
- scores need a tolerance, because two `ln` implementations differ in the last bits;
- a set of capabilities may be unordered.

There is also the circularity problem. Capturing one implementation's output as the expected value is the
default failure mode of conformance testing. The format must make the difference between a hand-derived
expectation and a generated one visible.

## Decision

1. **One case file, versioned twice:** `schemaVersion` for the file format, `contractVersion` for the
   contract it exercises.
2. **A case is opaque input plus an explicit comparison:**

   ```json
   {
     "id": "tokenize-unicode",
     "op": "tokenize",
     "input": "Ação crédito",
     "expected": ["ação", "crédito"],
     "compare": "exact",
     "tags": ["unicode"],
     "note": "Hand-derived from contract §3, rule 2.",
     "source": "hand"
   }
   ```

3. **Comparators are a registry, one per case, never implicit:**

   | Comparator | Semantics | Blind spot |
   |---|---|---|
   | `ids` | Ordered sequence of identifiers extracted by a `path` | Ignores everything not at `path` |
   | `exact` | Deep equality after NFC normalization | Brittle to extra fields and float formatting |
   | `json-subset` | Every key in `expected` must match; extra keys ignored | Hides unexpected extra data |
   | `tolerance` | Numeric equality within `tolerance` | A change smaller than the tolerance slips through |
   | `unordered-set` | Same elements, any order; duplicates collapse | Cannot detect duplicate-count changes; use `multiset` |

4. **`source` is `hand` by default.** `reference` (captured from a reference implementation) and `llm`
   (proposed by a model) are allowed for coverage, require `reviewedBy`, and are reported as generated. A
   generated expectation is never the default and never silently replaces a hand one.
5. **Errors compare codes, not messages.** A message change is not a divergence.
6. **NFC normalization is the default** for text comparison. `--no-normalize` is an explicit opt-in for
   byte-level cases.
7. **Every comparator ships with a mutant fixture** that proves it can fail.

## Consequences

**Good**

- One schema serves tokenizers, rankings, structured answers and error cases.
- The comparison semantics are visible in the case, not hidden in code.
- Hand-derived and generated expectations are distinguishable in review and in the report.
- The blind spots are documented, so a user can choose the comparator that fits the claim.

**Bad**

- Five comparators are more surface than one `deepEqual`; each needs tests and docs.
- `json-subset` can hide extra data; `tolerance` can hide small changes. Both are stated, not eliminated.
- A case author must choose a comparator; a wrong choice can make a suite pass for the wrong reason.
- The `path` extraction for `ids` is a small expression language; it must stay small or it becomes a
  configuration language.

## Alternatives rejected

| Alternative | Why rejected |
|---|---|
| Single deep-equal | Too brittle for prose, trace ids and float formatting |
| Capture from a reference implementation | Circular; proves mutual agreement, not spec conformance |
| Property-based testing only | Valuable complement, but cannot catch a tokenizer divergence that is internally consistent |
| Snapshot files per worker | Opaque diffs; encourages accepting the new output without review |
| Comparator inferred from the output type | Hides the decision; a string could be a token, an id or a message |

## Follow-up

- `docs/comparators.md` documents each comparator with examples and blind spots.
- `multiset`, `sequence` and `hash` are v0.3 candidates, not v0.1.
- `parity explain <case>` prints the comparator and its blind spot.

## Amendment (2026-11-22) — V1 ships four comparators

The V1 cut ships `ids`, `exact`, `json-subset` and `tolerance`. `unordered-set` is deferred to SPEC-002
because its duplicate semantics need a `multiset` decision; shipping it early would add a false-negative
surface before the self-test and mutation score are in place.

## Amendment (2026-11-30) — error-code comparison and `path` on `exact`

- Rule 5 is implemented. A case with `compare: exact` and `path: error.code` expects a typed worker error
  (`ok: false`). Only `error.code` is compared; `error.message` is never compared. A worker that answers
  `ok: true` diverges, with the worker's output as `actual`. For any other case, `ok: false` is a worker error
  (`E_WORKER`, exit `2`). Owner-approved 2026-11-29.
- The `exact` row of the comparator table gains `path`: the value is extracted first and `mask` applies to the
  extracted value. `json-subset` still rejects `path`. The blind spots above are unchanged.
- `parity mutant` does not apply its mutations to error replies. This is a documented blind spot of the mutant
  check, not of the comparator.
- `parity explain <case>` prints the comparator's blind spot, built from comparator, `path` and `mask`.
- Evidence: `docs/evidence/AC-001-05.md` (2026-11-30).

## Amendment (2026-12-01) — path projection and tolerance keys

Orchestrator decision, 2026-12-01; confirmed by the owner 2026-12-01.

- `tolerance` rejects unexpected object keys. The field is reported as `<path> (unexpected key)`. Use `mask` for
  volatile keys.
- A plain path segment projects over a list only directly after an explicit `name[]` segment. Otherwise a list at
  that segment is a path-not-found divergence. This closes a false green: path `ids` on output `[]` matched
  expected `[]`.
- Evidence: `docs/evidence/AC-001-05.md` (Phase 5 section, 2026-12-01).
