# Comparators

Every case declares how its output is compared. There is no implicit equality. This document defines each
comparator, its blind spot and the mutant that proves it can fail.

## 1. `ids` — ordered identifiers

**Use for:** rankings, search results, any ordered list of stable handles.

**Semantics:** extract a list of identifiers from the output with `path`, compare the lists element by
element, in order. The identifier is a string; the harness does not parse it. A `path` segment missing from
the output is a divergence: the field is `<path> (path not found)` and the actual value is `null`, even when
the expectation is `null`. A present `null` still matches `null`. `path` is accepted only with `ids` and
`tolerance`.

```json
{
  "compare": "ids",
  "path": "results[].docId",
  "expected": ["ops-credentials#00", "ops-credentials#01", "ops-runbook#02"]
}
```

**Blind spot:** everything not at `path` is ignored — scores, titles, text. That is intentional: ordering
parity is the claim, not payload parity.

**Mutant:** swap two identifiers in one worker's output. The suite must fail and name the first differing
position.

## 2. `exact` — deep equality

**Use for:** token lists, scalar values, small structured objects where every field matters.

**Semantics:** deep equality after NFC normalization. Arrays are ordered. Object key order is irrelevant.
Numbers compare by value, not by textual formatting (`1` equals `1.0`). Types are strict: a boolean never
equals a number, so `true` does not match `1`. `NaN` never matches, not even `NaN`. `mask` is accepted with
`exact`, `json-subset` and `tolerance`.

```json
{
  "compare": "exact",
  "expected": ["ação", "crédito"]
}
```

**Blind spot:** extra fields and float formatting. A worker that adds a `traceId` fails `exact` even when
the meaningful payload matches. Use `json-subset` when extra fields are legitimate.

**Mutant:** change one token, one digit or one nested value. The suite must fail.

## 3. `json-subset` — selected fields

**Use for:** structured answers where prose, trace ids or timestamps legitimately differ.

**Semantics:** every key present in `expected` must be present and equal in the output. Extra keys in the
output are ignored. Arrays are ordered; `unordered` is deferred to SPEC-002.

```json
{
  "compare": "json-subset",
  "expected": {"grounded": true, "citations": ["ops-credentials#02"]}
}
```

**Blind spot:** extra data is invisible. A worker that returns a wrong `traceId` or an unexpected extra
citation field passes. The comparator is for "these fields must match", not "the payload is identical".

**Mutant:** change a nested value inside `expected`. The suite must fail.

## 4. `tolerance` — numeric proximity

**Use for:** scores, metrics, any float where the contract allows last-bit differences.

**Semantics:** numeric values compare within `tolerance` (absolute difference). Non-numeric values compare
exactly. Nested structures are traversed; every numeric leaf is checked. `path` selects a sub-value when the
claim is about one field; a missing `path` segment is a divergence (see `ids`). A boolean is not a number,
and `NaN` never matches. `tolerance` is accepted only with `compare: tolerance`.

```json
{
  "compare": "tolerance",
  "tolerance": 0.0001,
  "path": "metrics.score",
  "expected": 0.8421
}
```

**Blind spot:** a change smaller than the tolerance slips through. The tolerance is a drift detector, not an
equality assertion. Document the value and why it was chosen.

**Mutant:** shift one numeric leaf by `2 × tolerance`. The suite must fail.

## 5. `unordered-set` — same elements, any order

> **Status:** not in V1. Deferred to SPEC-002 with the `multiset` decision.

**Use for:** capability lists, tag sets, any collection where order is not part of the claim.

**Semantics:** the output and the expectation contain the same elements, in any order. Duplicates collapse.

```json
{
  "compare": "unordered-set",
  "expected": ["tokenize", "search", "answer"]
}
```

**Blind spot:** duplicate counts. `["a","a","b"]` and `["a","b"]` are the same set. If duplicate counts
matter, use `multiset` (v0.3) or `ids` with a stable order.

**Mutant:** remove one element. The suite must fail.

## 6. Errors

**Use for:** invalid input, missing resources, contract violations.

**Semantics:** compare `error.code` only. The message is for humans and may change. A worker that returns
the right code with a different message matches; a worker that returns the wrong code diverges.

> **Status: planned, not yet supported.** The example below is rejected in Phase 1: `path` is accepted only
> with `ids` and `tolerance`, so `compare: exact` with `path` is a config error (exit `2`). Error-code
> comparison is planned for a later phase (owner-approved). Until then, this section is not a V1 guarantee.

```json
{
  "compare": "exact",
  "path": "error.code",
  "expected": "INVALID_ARGUMENT"
}
```

**Blind spot:** a wrong message is invisible. That is intentional: messages are not contract.

**Mutant:** change the code. The suite must fail.

## 7. `mask` — volatile fields

**Use for:** fields that legitimately change between runs — latency, timestamps, trace ids, durations.

**Semantics:** before any comparison, top-level keys listed in `mask` are removed from both the expectation
and the output. The rest of the claim is unchanged. `mask` composes with `exact`, `json-subset` and
`tolerance`; it is not a comparator of its own.

```json
{
  "compare": "json-subset",
  "mask": ["latencyMs", "traceId"],
  "expected": {"grounded": true, "score": 0.84}
}
```

**Blind spot:** a masked field is invisible, including when it is missing entirely. Mask only fields that
are genuinely not part of the contract. Nested masking is not in V1.

**Mutant:** change the unmasked payload while the masked field varies. The suite must still fail.

## 8. Choosing a comparator

| Output | Comparator | Why |
|---|---|---|
| Token list | `exact` | Order and content are the claim |
| Ranked identifiers | `ids` | The claim is order, not scores |
| Structured answer | `json-subset` | Prose and trace ids are not the claim |
| Numeric vector | `tolerance` | Last-bit differences are legitimate |
| Capability list | `unordered-set` | Order is not the claim |
| Error | `exact` on `error.code` (planned, §6) | Messages are not contract |

## 9. Rules

1. A case without `compare` uses `cases.defaultCompare`; if neither exists, it is a config error.
2. An unknown comparator is a config error (exit `2`), never a silent pass.
3. A comparator without a mutant fixture is not done.
4. A comparator's blind spot is documented here before it is implemented.
5. NFC normalization is always on in V1; `--no-normalize` is deferred.
6. Comparator options a comparator would ignore are a config error (exit `2`), never silently dropped:
   `path` only with `ids` and `tolerance`; `mask` only with `exact`, `json-subset` and `tolerance`;
   `tolerance` only with `tolerance`; `expected` is rejected with `compare: none`. An empty `path` is
   rejected. Non-string `compare`, `status` or `source` values are config errors, not crashes.
7. Types are strict: a boolean never equals a number in any comparator; `NaN` never matches.
8. A missing `path` segment in the output is a divergence (`<path> (path not found)`, actual `null`).
9. A case with status `skipped` or `known-divergence` requires a non-empty `reason`; `reason` is rejected on
   `active` cases. A run that executes zero cases is a config error (exit `2`).

Tests: `tests/test_compare.py`, `tests/test_cases.py`, `tests/test_api.py::test_all_skipped_run_is_a_config_error`.
Evidence for Phase 1: `docs/evidence/AC-001-05.md`.
