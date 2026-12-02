# NFR — Benchmark: 100 cases × 3 workers (T-064)

- Date: 2026-12-01
- Environment: Windows 10.0.19045, Python 3.12.10
- Workers: Python, Node, Python (`scripts/benchmark.py`)
- Command: `python scripts/benchmark.py`

## Output

```text
startup: 0.20s (target < 2s)
run: 100 cases x 3 workers = 300 comparisons in 0.16s (target < 10s)
peak memory: 24 MB (target < 200 MB)
```

## Verdict

PASS locally on Windows for the three targets (startup < 2 s, run < 10 s, peak memory < 200 MB).
Measured locally only; no CI run of the benchmark is recorded.

## 2026-12-02 — Benchmark on CI

- Source: GitHub Actions stability run 46780455737 (2026-12-02 UTC, commit 05b1711), https://github.com/Steinantonio/parity-harness/actions/runs/46780455737; command `python scripts/benchmark.py` in job `stability`.

```text
stability (ubuntu-latest):  startup: 0.05s (target < 2s)
stability (ubuntu-latest):  run: 100 cases x 3 workers = 300 comparisons in 0.09s (target < 10s)
stability (ubuntu-latest):  peak memory: 27 MB (target < 200 MB)
stability (windows-latest): startup: 0.11s (target < 2s)
stability (windows-latest): run: 100 cases x 3 workers = 300 comparisons in 0.18s (target < 10s)
stability (windows-latest): peak memory: 27 MB (target < 200 MB)
```

Verdict: PASS on both operating systems.
