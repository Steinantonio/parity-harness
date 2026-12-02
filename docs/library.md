# Library API

The CLI is a thin adapter over `parity_harness.api.run`. Use the library when you want to run a
parity check from your own Python code, such as a test suite or a build script.

## Install

```
python -m pip install parity-harness
```

Python 3.12 or newer. Workers are separate processes; the example workers need `python` and
`node` (Node 22 or newer) on `PATH`.

## Trust

The library never prompts. The `--yes` confirmation is a CLI-only trust boundary. A config
declares commands that the harness spawns as worker processes, so a library caller is
responsible for trusting the config (and the cases and contract it references) before calling
`run`. Never load a config from an untrusted source.

## Minimal example

<!-- tested -->
```python
from parity_harness.api import run
from parity_harness.cases import load_cases
from parity_harness.config import load_config
from parity_harness.supervisor import ProcessWorker

config = load_config("examples/tokenizer/parity.yaml")
case_file = load_cases(config.path.parent / config.cases.file, config.cases.default_compare)
workers = [ProcessWorker(worker, base_dir=config.path.parent) for worker in config.workers]
try:
    report = run(config, case_file, workers, fail_fast=False)
finally:
    for worker in workers:
        worker.close()

print(report.render_text())
raise SystemExit(report.exit_code)
```

`run(config, case_file, workers, *, fail_fast=True)` returns a `Report`:

| Member | Meaning |
|---|---|
| `report.ok` | `True` when every comparison is matched, skipped or waived and no harness error occurred; any divergence or error makes it `False` |
| `report.exit_code` | The exit code the CLI would use (`0` when green) |
| `report.comparisons` | One entry per case and worker |

`fail_fast=True` finishes the current case on every worker, then stops before the next case if any
comparison of that case diverged or errored; `False` runs every case and aggregates.

## Case files

`run` needs a `CaseFile`, the object `load_cases` returns. A bare list of cases raises
`TypeError`, because the file also carries the contract version and the fingerprint inputs.

## Report formats

```python
report.render_text()               # human-readable text
report.to_json()                   # stable JSON, byte-identical for identical inputs
report.to_junit()                  # JUnit XML
report.to_sarif(artifact_uri=None) # SARIF; pass the cases file uri to link results to it
```

Each returns a string. The CLI writes them with LF line endings and a trailing newline.

## Mutant check

A mutant check proves the suite can fail: it corrupts one worker's answers and expects the
comparison to notice.

```python
from parity_harness.mutant import DEFAULT_MUTATION, check_mutant

results = check_mutant(
    config, case_file, workers, mutation=DEFAULT_MUTATION, worker_id=None, case_id=None
)
for result in results:
    print(result.worker_id, result.detected, result.error)
```

`mutation` is one of the names in `parity_harness.mutant.MUTATIONS` (the CLI default is
`parity_harness.mutant.DEFAULT_MUTATION`). Leave `worker_id` and `case_id` as `None` to check
every worker with the first suitable case. Close the workers in a `finally` block, as above.
