# ADR 0002 — Worker protocol: NDJSON over stdio

- **Status:** Accepted
- **Date:** 2026-11-21
- **Deciders:** repo owner
- **Contract impact:** defines the only integration surface between the harness and an implementation

## Context

The harness must run implementations written in languages it does not import. Four integration surfaces
were considered:

| Surface | Shape | Strength | Weakness |
|---|---|---|---|
| In-process binding | FFI / native module | Fastest | One binding per language; ABI and packaging pain |
| HTTP | Each worker runs a server | Language-neutral; observable | Ports, auth, lifecycle, more moving parts |
| One-shot exec | `cmd` per case | Trivial to adopt | Process startup per case; no state; slow for 1,000 cases |
| Long-lived stdio | One process, framed messages | Language-neutral; fast; debuggable | The worker must implement a small protocol |

The demo already uses a one-shot CLI for parity (`tests/conformance/parity_runner.py:19-44`) and a
long-lived HTTP server for the MCP smoke (`scripts/smoke.ps1:45-75`). The first is simple but slow and
stateless; the second is realistic but heavy for a first version.

## Decision

1. **A worker is a long-lived process** started by the harness.
2. **The wire format is NDJSON over stdin/stdout, UTF-8.** One JSON object per line. Logs go to stderr.
3. **Two operations in v0.1:** `describe` and `run`.
   - `describe` returns `name`, `contractVersion` and `capabilities`.
   - `run` receives one case and returns one output or one typed error.
4. **Strict request/response ordering.** The harness sends the next request only after the previous response
   with the same `id`. Out-of-order or unknown ids are protocol errors.
5. **The harness owns the lifecycle:** spawn, timeout, kill the process tree, capture the last 20 lines of
   stderr.
6. **One-shot `exec` is an adapter, not the default.** It exists for legacy CLIs and for adoption; it is
   slower and loses state.
7. **HTTP and MCP are adapters over the same comparator core**, added in SPEC-002. They do not change the
   comparison model.

## Consequences

**Good**

- Any language with stdin/stdout can be a worker; no SDK, no binding, no server.
- The protocol is easy to debug by hand: pipe a JSON line, read a JSON line.
- The supervisor is the only OS-facing component, so the comparison core stays pure and testable.
- Timeouts and crashes are handled in one place.

**Bad**

- Process startup and framing are overhead; a 1,000-case run pays for it once, not per case, but it is still
  measurable.
- Workers must respect stdout discipline; a stray `print` is a protocol error. `--lenient-stdout` is an
  escape hatch, not the default.
- The harness must handle encoding, partial lines and process-tree killing on three platforms.
- A worker that needs shared state across cases must keep it; the harness does not reset between cases.

## Alternatives rejected

| Alternative | Why rejected |
|---|---|
| In-process bindings | One binding per language; defeats language-agnosticism; ABI/packaging burden |
| HTTP-first | Requires a server per worker; ports, auth and lifecycle for a v0.1 that does not need them |
| One-shot exec only | Process startup per case; no state; too slow for the 1,000-case target |
| gRPC | Schema and codegen overhead for two operations; harder to debug by hand |
| Length-prefixed binary | Faster, but unreadable and harder for a stranger to implement |

## Follow-up

- `docs/glossary.md` defines `worker`, `describe`, `run`, `protocol error`.
- AC-001-11 is the acceptance criterion for ordering and framing.
- SPEC-002 adds the `http` and `mcp` adapters without changing the core.

## Amendment (2026-11-30) — no stdout escape hatch; trust boundary

- The "Bad" bullet on stdout discipline is amended: `--lenient-stdout` is removed from V1 (owner decision of
  2026-11-29). Stdout is protocol-only, and a stray write is a protocol error (`E_PROTOCOL`, exit `2`). Decision 2
  above is unchanged.
- A worker is a process started from a config command. Before any spawn, `run`, `gate` and `mutant` print each
  worker id, argv, cwd and resolved executable, and require an interactive confirmation or `--yes` (constitution
  art. 10; `specs/001-harness-core/spec.md` §6). This does not change the protocol.
- The stdout line cap is no longer only a constant: `--max-payload` (bytes, default 16 MiB, at most 1 GiB) on
  `run`, `gate` and `mutant`. A stdout reader failure is reported as `E_PROTOCOL` for the request, never as a
  timeout.
- Evidence: `docs/evidence/AC-001-11.md` (Phase 2) and `docs/evidence/AC-001-15.md` (2026-11-30).
