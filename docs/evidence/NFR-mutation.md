# NFR — Mutation score for the comparator core (T-052)

- Date: 2026-12-01
- Spec: SPEC-001 (Definition of done: mutation score for the comparator core ≥ 80%)
- Environment: Windows 10.0.19045, Python 3.12.10, cosmic-ray 8.9.0, below-normal priority, sequential
- Scope: `src/parity_harness/compare.py`
- Command: `python scripts/mutation.py`
- Status: gate definition below is an orchestrator decision of 2026-12-01; owner confirmation pending.

## Output (final run)

```text
mutants: 195, killed: 190, survived: 5, incompetent: 2
```

Wall time 403 s. The 99 annotation-only `|` mutants are excluded (see gate definition).

| Score | Formula | Value |
|---|---|---|
| Gated (gate) | killed / (mutants − annotation-only `|` − incompetent) = 190 / 195 | 97.4% |
| Raw (always reported) | killed / (mutants − incompetent) = 190 / 294 | 64.6% |

Earlier run, before the path fix: 183/188 = 97.3% gated.

## Gate definition

- Gate: gated score ≥ 80%.
- The 99 excluded mutants replace `|` inside type annotations. `compare.py` has `from __future__ import annotations`,
  so annotations never execute and these mutants are equivalent by construction.
- `scripts/mutation.py` excludes them only after an `ast` check proves every `|` in the module is inside an
  annotation; otherwise it excludes nothing.
- Survivors are listed below; each is either killed by a test or documented as equivalent.

## Survivors

| Mutant | Disposition |
|---|---|
| `_strict_equal`: `or` → `and` (two sites) | Equivalent. The fall-through returns `False`. |
| `==` → `is` on bools | Equivalent. Bools are singletons. |
| tolerance unexpected-key: `-` → `^` | Equivalent. Keys of expected missing from actual already returned earlier. |
| `projecting = False` → `True` | Killed by the control `ids/path-plain-after-projected-plain` (`tests/data/negative_controls.json`), added after this run. Not re-measured. |

## Safety

- The script backs up `compare.py` and verifies its sha256 after the run.
- A broken test command aborts at `cosmic-ray baseline`. Checked with a throwaway config:
  `cosmic-ray baseline failed with exit code 1`, module untouched.

## Verdict

Gated score 97.4% ≥ 80%, on the local run. Not yet run in CI: the `mutation` job of `.github/workflows/stability.yml`
(Linux, 30 min) runs on owner push with `[stability]` or on dispatch.
