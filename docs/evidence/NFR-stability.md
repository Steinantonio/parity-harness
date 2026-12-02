# NFR — No flaky test: repeated runs (T-068)

- Date: 2026-12-01
- Environment: Windows 10.0.19045, Python 3.12.10, below-normal priority
- Rule: no retry. Any failing iteration fails the whole check. The example JSON report must be byte-identical
  across iterations.
- Command: `python scripts/stability.py --iterations 5`

## Output (local sample)

```text
iteration 1/5 ok in 27.9s
...
iteration 5/5 ok in 26.2s
stability: 5/5 iterations green, report identical
```

Iterations 2 to 4 are elided here; the record shows only the first and last lines and the summary line.

## CI workflow (not yet run)

`.github/workflows/stability.yml`:

- Triggers: `workflow_dispatch`, or a push to `develop` whose head commit message contains `[stability]`.
  `workflow_dispatch` works only once the file is on the default branch.
- Job `stability`: Linux and Windows, 150 min, 100 iterations.
- Job `mutation`: Linux, 30 min (see `docs/evidence/NFR-mutation.md`).

## Verdict

PARTIAL. The 5-run local sample is green. The 100-iteration runs on Linux and Windows have not run yet
(owner push or dispatch). T-068 stays open until they pass with no retry.

## 2026-12-02 — 100 iterations on CI (Linux and Windows)

- Source: GitHub Actions stability run 46780455737 (2026-12-02 UTC, commit 05b1711), https://github.com/Steinantonio/parity-harness/actions/runs/46780455737
- Command (job `stability`, matrix ubuntu-latest and windows-latest): `python scripts/stability.py --iterations 100 --no-low-priority`
- Filtered with `gh run view 46780455737 --log`; 200 lines `iteration N/100 ok` in total (100 per OS).

```text
stability (ubuntu-latest):  iteration 1/100 ok in 19.0s
stability (ubuntu-latest):  iteration 100/100 ok in 17.6s
stability (ubuntu-latest):  stability: 100/100 iterations green, report identical
stability (windows-latest): iteration 1/100 ok in 25.3s
stability (windows-latest): iteration 100/100 ok in 23.2s
stability (windows-latest): stability: 100/100 iterations green, report identical
```

Job times: ubuntu-latest 29m44s, windows-latest 40m16s.

### Verdict

PASS — 100 consecutive iterations of the full suite, `parity selftest` and the example run, with no retry and a
byte-identical JSON report in every iteration, on both operating systems (T-068).
