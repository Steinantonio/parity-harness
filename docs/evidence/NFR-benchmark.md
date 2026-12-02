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
