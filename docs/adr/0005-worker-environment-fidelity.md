# ADR 0005 — Worker environment fidelity: the harness must not fix the worker

- **Status:** Accepted
- **Date:** 2026-12-09 (proposed and accepted the same day)
- **Deciders:** repo owner
- **Contract impact:** amends AC-001-10; changes the default worker environment; no change to the NDJSON
  protocol or to comparator semantics

## Context

`ProcessWorker._start` builds the worker environment and then adds two runtime-specific defaults
(`src/parity_harness/supervisor.py:319-320`):

```python
env.setdefault("PYTHONIOENCODING", "utf-8")
env.setdefault("PYTHONUTF8", "1")
```

This is documented as a feature: `docs/evidence/AC-001-10.md:15` — *"the harness forces UTF-8 for its own
output and worker stdio"* — and it mitigates risk R-11, Windows cp1252 (`docs/risks.md:22`).

A real defect motivated this ADR. In a production voice pipeline, a Node parent writes UTF-8 NDJSON to a
Python worker's stdin; the worker decodes with the Windows ANSI code page. `coração` arrives as
`coraÃ§Ã£o`, and a TTS engine reads the mojibake aloud (`ª` becomes "ordinal feminino"). The one-line fix is
the same `sys.stdin.reconfigure(encoding="utf-8")` that the shipped example worker already has
(`examples/tokenizer/workers/python/worker.py:53-54`).

Reproduced on Windows 11 with the harness's own example worker, reconfigure lines removed:

| Scenario | Result |
|---|---|
| Node parent writes UTF-8 to the worker's stdin, no env overrides | `stdin.encoding = cp1252`; text corrupted |
| The same worker under `parity run` | **OK, exit 0** |
| The same worker under `parity run` with `env: {PYTHONUTF8: "0", PYTHONIOENCODING: cp1252}` | `E_PROTOCOL`, exit 2 |

The harness repaired the worker before testing it. A worker that is broken in its host application is
reported green, which is a false green of a kind the comparator work does not cover: the comparison is
honest, the environment is not.

Two distinct guarantees were conflated:

| Guarantee | Owner | Verdict |
|---|---|---|
| The wire is UTF-8, strict, both directions | Harness | Correct today, must stay |
| The worker decodes its own stdin as UTF-8 | Worker | The harness currently does this for it |

`docs/research/0002-environment-matrix.md:68` states "Force UTF-8 on both sides", which is the wire
guarantee extended past its boundary.

## Decision

1. **The worker environment is `effective_env(worker.env)` and nothing else.** The two `setdefault` calls are
   removed. The harness inherits its own environment (including anything the operator exported) and applies
   the overrides declared in `parity.yaml`; it adds no runtime-specific variable.
2. **The wire guarantee is unchanged and explicit.** The harness writes UTF-8 bytes and decodes worker stdout
   as strict UTF-8; invalid bytes are `E_PROTOCOL`. This is about the pipe, not about the worker's internals.
3. **`worker.env` is the only supported way to add variables.** The pre-spawn approval block already prints the
   resolved executable and every override (`tests/test_cli.py::test_approval_list_shows_executable_and_sorted_env`),
   so the environment stays visible.
4. **A negative control proves the harness can fail for this reason.** A fixture worker that reads stdin with
   the platform default must fail a non-ASCII case on a cp1252 system.
5. **Every worker the harness generates sets its own encoding explicitly.** Already true
   (`src/parity_harness/scaffold.py:153-154`, `src/parity_harness/selftest.py:70-71`); the ADR records why, so
   it is not removed as noise in a later cleanup.

## Consequences

**Good**

- A worker's own I/O behavior is what gets tested. The encoding class of defect (silent, cross-language,
  invisible in a demo) becomes detectable, which is the project's stated reason to exist.
- No hidden state in the worker environment: `parity.yaml` plus the operator's shell explain everything.
- The example and scaffolded workers keep passing, because they already set UTF-8 themselves.

**Bad**

- A third-party Python worker written against 0.1.0 may rely on the injected variable. It now has to add the
  two `reconfigure` lines. This is a breaking change before 1.0 and needs a CHANGELOG entry and a migration note.
- On a system with a non-UTF-8 locale, more workers fail. That is the intent, but it costs support time.
- `scripts/demo.ps1:37-38` and `scripts/demo.sh:23-24` export `PYTHONUTF8`/`PYTHONIOENCODING` for the harness
  process; workers inherit them. The demo stays green either way, so the negative control must clear these
  variables itself instead of relying on the ambient environment.

## Alternatives rejected

| Alternative | Why rejected |
|---|---|
| Keep the injection, document it as a feature (status quo) | Keeps the false green for every worker that never declares the dependency; the failure mode is exactly the one the tool promises to surface |
| Opt-in injection (`envMode: utf8`) | `worker.env` already expresses this without new config surface; a mode flag adds a second way to say the same thing |
| Inject only when the worker "looks like Python" | Language sniffing in the supervisor; hidden state and a new failure mode when the guess is wrong |
| Inject, but warn | A warning in a green report is not a failure; the run still exits `0` |
| Require a `describe` field declaring encoding | The worker would have to be honest about a property it is getting wrong; declarative, unverifiable, and a protocol change for a host-side problem |

## Follow-up

- Spec delta and implementation plan: `specs/001-harness-core/amendments/0001-worker-environment.md`.
- `docs/risks.md` R-11 wording changes from "Force UTF-8" to "prove the worker sets it itself" once this ADR
  is accepted.
- `AC-001-10` is rewritten; `docs/evidence/AC-001-10.md` gains a section for the negative control.

## Decision record (owner, 2026-12-09)

| # | Question | Decision |
|---|---|---|
| 1 | Does `parity doctor` fail when the operator's locale is not UTF-8? | **No.** Informational line only: the worker may set its own encoding, and a hard failure would block a legitimate setup (AC-001-10b) |
| 2 | Breaking change in 0.1.x or wait for 0.2? | **Now, in 0.1.x.** There is no external worker to migrate; shipping the false green and retracting the claim later is more expensive |
| 3 | Is the blast radius acceptable? | **Yes**, including third-party Python workers that rely on the injected variable: they must add the two `reconfigure` lines the scaffolds already generate |

### Blast radius (recorded for the release note)

- **Workers that change behavior:** only ones that depend on `PYTHONUTF8`/`PYTHONIOENCODING` being injected —
  in practice Python workers that never set their own stdio encoding. The shipped example
  (`examples/tokenizer/workers/python/worker.py:53-54`), every worker from `parity init`
  (`scaffold.py:153-154`) and every selftest fixture (`selftest.py:70-71`) already set it and keep passing.
- **Unchanged:** NDJSON protocol, request ids and ordering, comparators, `mask`, report formats (text, JSON,
  JUnit, SARIF), exit codes `0/1/2/3/4`, config schema, fingerprints.
- **Changes together because it shares the supervisor:** `run`, `gate`, `mutant`, and the library `run()`.
- **Operator-visible:** a Python worker that used to pass may now fail on a cp1252 system, with the worker's
  own decode error surfaced instead of hidden. `python -X utf8` or the two `reconfigure` lines are the fixes.
- **Not in scope:** the harness's own stdout/stderr forcing (`cli.py:48`) stays; it is the harness's output,
  not the worker's.
- **Rollback:** restore the two `setdefault` calls; no data or contract migration.
