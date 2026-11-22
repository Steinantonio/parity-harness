# Roadmap

No dates. Phases end when their exit criterion is met, not when a calendar says so.

V1 is MIT and free. There is no paid tier and no sales motion; the roadmap is driven by adoption signals
(see [`docs/use-cases.md`](use-cases.md) §6), not by revenue.

## v0.0 — Documentation (current)

**Scope:** brief, constitution, SPEC-001, plan, tasks, ADRs, research, risks, glossary, traceability.

**Exit criterion:** SPEC-001 approved; blocking questions Q-01…Q-07 closed; three external reviews recorded.

**Non-goals:** any production code, any published package, any demo.

The gate is not special to v0.0. Every later phase starts with its own approved spec and closed blocking
questions; SPEC-001 is simply the first one.

## v0.1 — CLI core

**Scope:**

- `parity init`, `doctor`, `run`, `gate`, `mutant`, `explain`.
- `parity.yaml` and `cases.json` with strict validation.
- Worker protocol: NDJSON over stdio, `describe` and `run`, timeout and kill tree.
- Two demo workers: Python and Node.
- Five comparators: `ids`, `exact`, `json-subset`, `tolerance`, `unordered-set`.
- Text and JSON reports.
- Windows and Linux CI.

**Exit criterion:** AC-001-01…12 have evidence; the demo runs in under five minutes on a clean clone; the
mutant suite fails when it should.

**Non-goals:** HTTP, MCP, GitHub Action, plugin API, case generator, contract registry.

**Estimate:** 9–12 focused days after approval.

## v0.2 — CI and transports

**Scope:**

- JUnit XML and SARIF reports, validated in CI.
- GitHub Action wrapper.
- HTTP transport and MCP stdio/HTTP adapters.
- Stable exit codes documented in the README.
- A container image for CI.

**Exit criterion:** a divergence appears as a JUnit failure and a SARIF finding; an MCP server can be a
worker without a custom adapter.

**Non-goals:** hosted service, dashboard, parallel sharding.

**Estimate:** 2–3 weeks.

## v0.3 — Ecosystem

**Scope:**

- Plugin API for comparators and reporters.
- `parity record` with `source: reference`, review workflow and a warning.
- `sequence` and `hash` comparators for streams and binary payloads.
- A contract registry (index of published contracts, not a broker).
- Docs site with runnable examples.

**Exit criterion:** a third party adds a comparator without forking the core; a generated case is visibly
labeled and reviewed.

**Non-goals:** a marketplace, a paid tier, a hosted runner.

**Estimate:** 4–6 weeks.

## v1.0 — Stable

**Scope:**

- Semver for the config schema and the CLI.
- Backward-compatibility policy.
- A migration guide from v0.x.
- At least three external users with a public contract.

**Exit criterion:** a breaking change requires a major version and a migration note; the config schema has
not changed in two minor releases.

**Non-goals:** becoming a general-purpose test framework.

## What each phase deliberately kills

| Phase | Kills |
|---|---|
| v0.1 | "It is only a demo script" |
| v0.2 | "It does not fit my CI" |
| v0.3 | "It only works for the author's languages" |
| v1.0 | "It will break under me" |

## Dependencies between phases

- v0.1 depends on SPEC-001 approval.
- v0.2 depends on a stable report model (v0.1) and a stable protocol (v0.1).
- v0.3 depends on the plugin boundary being small enough to document (v0.2).
- v1.0 depends on real users, not on a plan.
