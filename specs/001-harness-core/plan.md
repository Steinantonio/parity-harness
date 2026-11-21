# PLAN-001 — Harness core

- **Status:** draft
- **Owner:** architect
- **Spec:** [`spec.md`](spec.md)
- **ADRs:** 0001 (docs first), 0002 (worker protocol), 0003 (vectors/comparators), 0004 (report/CI)
- **Last updated:** 2026-11-21

## 1. Architecture overview

```
┌──────────────────────────────────────────────────────────────┐
│ CLI (parity)                                                 │
│  init · doctor · run · gate · mutant · explain               │
└───────────────┬──────────────────────────────────────────────┘
                │
┌───────────────▼──────────────────────────────────────────────┐
│ Core (pure)                                                  │
│  config loader · case loader · comparator registry           │
│  gate · mutant planner · report model                        │
└───────────────┬──────────────────────────────────────────────┘
                │
┌───────────────▼──────────────────────────────────────────────┐
│ Supervisor (imperative shell)                                │
│  spawn worker · NDJSON framing · timeout · kill tree         │
│  capture stderr · enforce request/response order             │
└───────────────┬──────────────────────────────────────────────┘
                │ stdio (UTF-8, NDJSON)
     ┌──────────┼──────────┐
     ▼          ▼          ▼
  worker:py  worker:node  worker:dotnet
```

The core is pure and testable without spawning a process. The supervisor is the only component that touches
the OS. Reporters consume a plain report model, so adding a format never changes comparison logic.

## 2. Components

| Component | Responsibility | Must not |
|---|---|---|
| `cli` | Parse arguments, load config, call core, print report, return exit code | Compare outputs |
| `config` | Load and validate `parity.yaml`; apply defaults and env overrides | Know about workers' languages |
| `cases` | Load and validate `cases.json`; enforce schema and ids | Execute anything |
| `supervisor` | Spawn, frame NDJSON, enforce order, timeout, kill tree, capture stderr | Decide pass/fail |
| `compare` | Apply the declared comparator; return a structured difference | Read files or spawn processes |
| `report` | Build the report model; render text/JSON/JUnit/SARIF | Compare outputs |
| `gate` | Compare `contractVersion` across config and workers | Run cases |
| `mutant` | Produce a controlled divergence and assert the suite fails | Modify a user's repository |
| `scaffold` | Write the `init` template | Overwrite existing files without `--force` |

## 3. Config schema (v0.1)

```yaml
# parity.yaml
schemaVersion: 1
contract:
  name: retrieval-v1
  version: 1
  source: docs/tool-contract.md

workers:
  - id: py
    command: [python, -m, demo.worker]
    cwd: .
    env:
      PYTHONIOENCODING: utf-8
    timeout: 30s
  - id: node
    command: [node, demo/worker.mjs]
    timeout: 30s

cases:
  file: cases.json
  defaultCompare: ids

report:
  formats: [text]
  output: .parity/report

gate:
  failOn: [version-mismatch, worker-error, divergence]
```

Rules:

- `workers[].id` is unique, `^[a-z][a-z0-9-]*$`.
- `command` is an argv array, never a shell string. This avoids quoting bugs and makes the executed command
  printable.
- `timeout` accepts `500ms`, `30s`, `5m`; default `30s`.
- `cases.defaultCompare` is required when a case omits `compare`.
- Unknown keys are an error, not ignored. A typo must not silently disable a check.

## 4. Worker protocol (v0.1)

One JSON object per line, UTF-8, on stdout. Logs go to stderr.

**Request — describe**

```json
{"id":"1","op":"describe"}
```

**Response — describe**

```json
{"id":"1","ok":true,"result":{"name":"py","contractVersion":1,"capabilities":["tokenize","search"]}}
```

**Request — run**

```json
{"id":"2","op":"run","case":{"id":"tokenize-unicode","op":"tokenize","input":"Ação crédito"}}
```

**Response — run**

```json
{"id":"2","ok":true,"output":["ação","crédito"]}
```

**Response — error**

```json
{"id":"2","ok":false,"error":{"code":"INVALID_ARGUMENT","message":"input must be a string"}}
```

Rules:

- Exactly one response per request, with the same `id`, in order.
- The harness waits for a response before sending the next request.
- A response that is not valid JSON, or has an unknown `id`, is a protocol error (exit `2`).
- The harness never sends a request the worker did not advertise in `capabilities`.
- A worker that writes to stdout outside the protocol is a protocol error unless `--lenient-stdout` is set.

## 5. Case schema (v0.1)

```json
{
  "schemaVersion": 1,
  "contractVersion": 1,
  "cases": [
    {
      "id": "tokenize-unicode",
      "op": "tokenize",
      "input": "Ação crédito",
      "expected": ["ação", "crédito"],
      "compare": "exact",
      "tags": ["unicode", "locale"],
      "note": "Hand-derived from contract §3, rule 2."
    },
    {
      "id": "search-rotate-api-key",
      "op": "search",
      "input": {"query": "how do I rotate an api key", "k": 3},
      "expected": ["ops-credentials#00", "ops-credentials#01", "ops-credentials#02"],
      "compare": "ids",
      "source": "hand"
    }
  ]
}
```

Rules:

- `id` is unique and stable; renaming an id is a breaking change for reports.
- `expected` is required unless `compare: none`.
- `source` is `hand` (default), `reference` (captured from a reference implementation) or `llm` (proposed
  by a model). `reference` and `llm` require a `reviewedBy` field before commit.
- `tags` are free-form and used for filtering (`--tag unicode`).
- `note` explains why the expectation is what it is. A case without a note is a smell.

## 6. Directory layout (target)

```
parity-harness/
  README.md
  AGENTS.md
  parity.yaml                  # self-hosted demo config (later)
  docs/
    brief.md
    glossary.md
    risks.md
    roadmap.md
    traceability.md
    methodology.md
    comparators.md
    adr/
    research/
    evidence/
  specs/
    constitution.md
    README.md
    001-harness-core/
      spec.md
      plan.md
      tasks.md
  src/parity_harness/
    __init__.py
    cli.py
    config.py
    cases.py
    supervisor.py
    compare.py
    report.py
    gate.py
    mutant.py
    scaffold.py
    transports/
      stdio.py
  workers/
    python/worker.py
    node/worker.mjs
  tests/
    unit/
    integration/
    mutants/
  scripts/
    demo.ps1
    demo.sh
    bench.py
  templates/
    handoff.md
  .github/
    workflows/ci.yml
    ISSUE_TEMPLATE/
```

## 7. Phases

| Phase | Deliverable | Exit criterion | Estimate |
|---|---|---|---|
| P0 | Documentation, spec, ADRs, research | SPEC-001 approved; blocking questions closed | 2–3 days |
| P1 | Skeleton, config, cases, supervisor, 2 workers, `init`, `doctor` | AC-001-01, 02, 09, 10, 11, 12 | 4–6 days |
| P2 | Comparators, text/JSON reports, gate | AC-001-04, 05, 06 | 3–4 days |
| P3 | JUnit/SARIF, mutant, CI, demo scripts | AC-001-03, 07, 08 | 3–4 days |
| P4 | HTTP/MCP transports, GitHub Action, plugin API | SPEC-002/003 | 2–3 weeks |

The estimate is for one focused developer. It assumes the demo is the reference and no new language runtime
is added beyond Python, Node and .NET.

## 8. Dependencies and constraints

- Python 3.12 for the harness; `PyYAML` for config; `pytest` for tests.
- Node 22 and .NET 10 only for demo workers, not for the harness runtime.
- No network in unit tests. Integration tests may spawn local processes only.
- No paid dependency. CI uses GitHub Actions free tier.
- Windows and Linux must both pass from P1 onward.

## 9. Test strategy

| Layer | What it proves | Tool |
|---|---|---|
| Unit — config | Unknown keys fail; defaults apply; env overrides work | pytest |
| Unit — cases | Duplicate ids fail; missing `expected` fails; schema version mismatch fails | pytest |
| Unit — comparators | Each comparator passes a known match and fails a known divergence | pytest + mutant fixtures |
| Integration — supervisor | NDJSON order, timeout, kill tree, stderr capture | pytest + fake workers |
| Integration — demo | Two workers, ten cases, green report | script |
| Mutant | The suite fails when a worker is mutated | `parity mutant` |
| Cross-platform | Windows and Linux produce the same report | CI matrix |
| Negative control | A deliberately wrong expectation fails | fixture |

The test pyramid is deliberately bottom-heavy: most comparator behavior is unit-tested, and the demo is a
smoke test, not the only proof.

## 10. What could go wrong

See [`docs/risks.md`](../../docs/risks.md). The top three for this plan:

1. **Scope creep** — adding transports before the core is boring. Mitigation: P1 ships stdio only.
2. **Flaky Unicode/locale** — a comparator that passes on one machine and fails on another. Mitigation:
   explicit normalization rule, Windows + Linux CI, fixture with Turkish `I`, `ß`, NFC/NFD.
3. **False confidence** — a green suite that proves nothing. Mitigation: mutant mode is part of the
   definition of done, not an optional feature.

## 11. Alternatives considered

| Alternative | Why rejected | ADR |
|---|---|---|
| In-process adapters per language | Requires a binding per language; defeats language-agnosticism | 0002 |
| HTTP-first transport | Requires each worker to run a server; more moving parts for v0.1 | 0002 |
| Capture expectations from a reference implementation | Circular; proves mutual agreement, not spec conformance | 0003 |
| One comparator with options | Hides semantics; a case should declare its comparison | 0003 |
| Text-only report | Not consumable by CI | 0004 |
