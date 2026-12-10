# Research 0002 — Environment matrix

- **Status:** draft
- **Owner:** architect
- **Last updated:** 2026-11-21

This document fixes what "supported" means for v0.1, so the harness does not promise more than it tests.

## 1. Operating systems

| OS | Version | Role | Priority |
|---|---|---|---|
| Windows | 11 (dev machine) | Primary development; PowerShell 7 and 5.1 | P0 |
| Linux | Ubuntu 24.04 | CI; containers | P0 |
| macOS | 14+ | CI later; not a v0.1 gate | P2 |

The harness must produce the same report on Windows and Linux. The two known hazards are process spawning
(`cmd` vs `sh`) and stdio encoding (cp1252 vs UTF-8). Both are addressed in AC-001-10.

## 2. Runtimes and workers

| Runtime | Version | Role in v0.1 | Why this one |
|---|---|---|---|
| Python | 3.12 | Harness runtime + demo worker | Same runtime as the reference demo; fastest to build |
| Node | 22 LTS | Demo worker | Proves the harness does not import the worker |
| .NET | 10 | Demo worker (later in v0.1) | Same stack as the reference demo; proves a compiled worker |
| Go | 1.23+ | Not in v0.1 | Good v0.2 candidate; single binary |
| Rust | 1.80+ | Not in v0.1 | Good v0.2 candidate; no runtime |
| Java/Kotlin | 21+ | Not in v0.1 | JVM startup makes the demo slow |

A worker is any process that speaks the protocol. The harness has no SDK requirement. The demo ships two
workers (Python and Node) to prove that; .NET is added when the protocol is stable.

## 3. Transports

| Transport | v0.1 | v0.2 | What it proves |
|---|---|---|---|
| `stdio` (long-lived process) | yes | yes | Language-agnostic; the default |
| `exec` (one-shot command) | optional | yes | Legacy CLIs; no protocol implementation needed |
| `http` (JSON request/response) | no | yes | Services and containers |
| `mcp-stdio` | no | yes | MCP servers as workers |
| `mcp-http` | no | yes | Remote MCP servers |

`stdio` is the default because it is the only transport that works for every language without a server,
a port, or a network. HTTP and MCP are adapters over the same comparator core, not a second architecture.

## 4. Contract shapes in scope

| Shape | Example | Comparator | v0.1 |
|---|---|---|---|
| Token list | `["ação", "crédito"]` | `exact` | yes |
| Ranked identifiers | `["doc-a#00", "doc-b#01"]` | `ids` | yes |
| Structured object | `{"grounded": true, "citations": [...]}` | `json-subset` | yes |
| Numeric vector | `[0.8421, 0.7130]` | `tolerance` | yes |
| Unordered collection | `{"a","b","c"}` | `unordered-set` | yes |
| Scalar | `42` | `exact` | yes |
| Error code | `INVALID_ARGUMENT` | `exact` on code only | yes |
| Stream | NDJSON events | `sequence` | v0.3 |
| Binary | bytes | `hash` | v0.3 |

The harness does not interpret the domain. A case's `input` is opaque JSON; the worker decides what to do
with it.

## 5. Encoding and locale

| Concern | Rule | Test |
|---|---|---|
| Stdio encoding | UTF-8 on the wire in both directions; reject invalid UTF-8; the worker's own decoding is its responsibility, covered by a negative control (ADR-0005) | AC-001-10 |
| BOM | Strip a leading BOM before parsing | fixture |
| Line endings | Normalize CRLF to LF for text comparison; preserve for byte comparison | fixture |
| Unicode normalization | Compare NFC by default; `--no-normalize` opt-in | fixture |
| Turkish `I/ı` | `ToLowerInvariant` vs `str.lower()` is a known divergence; test it | case `tokenize-turkish-i` |
| German `ß` | `ß` vs `ss` is not a case-folding rule; test it | case `tokenize-german-sharp-s` |
| Emoji | Surrogate pairs and ZWJ sequences; compare code points, not grapheme clusters | case `tokenize-emoji` |
| Combining marks | `e` + U+0301 vs `é`; NFC normalizes | case `tokenize-combining` |

## 6. Numeric behavior

| Concern | Rule |
|---|---|
| Float formatting | Workers return JSON numbers; the harness never formats them for comparison |
| Tolerance | Per-case; default `0` (exact) unless the case declares a tolerance |
| Ranking | Compare identifiers, never floats, unless the case explicitly asks for scores |
| `-0.0` | Equal to `0.0` for tolerance; distinct for byte comparison |
| `NaN` / `Infinity` | Rejected in JSON by default; a worker that emits them is a protocol error |
| Rounding | The harness does not round; the worker's contract decides the payload precision |

## 7. Limits

| Dimension | v0.1 target | Test |
|---|---|---|
| Cases per run | 1,000 | benchmark |
| Workers per run | 5 | benchmark |
| Case payload | 1 MB | fixture |
| Total report | 10 MB | fixture |
| Worker startup | 2 s | timeout test |
| Per-case timeout | 30 s default; `500ms`–`5m` configurable | timeout test |
| Harness memory | < 200 MB | demo measurement |

## 8. CI matrix

| Job | OS | Runtime | What it runs |
|---|---|---|---|
| `python` | ubuntu-latest | Python 3.12 | unit + integration |
| `node` | ubuntu-latest | Node 22 | demo worker |
| `dotnet` | ubuntu-latest | .NET 10 | demo worker (when added) |
| `windows` | windows-latest | Python 3.12 | unit + integration + demo |
| `mutant` | ubuntu-latest | Python 3.12 | `parity mutant` must fail |

macOS is not a v0.1 gate. It is added when a user reports a platform-specific bug, not before.

## 9. Explicitly out of scope

- Browser, mobile, WASM and GPU workers.
- Non-deterministic ML models in v0.1. An LLM worker is a v0.3 concern and needs a `nondeterministic` mode;
  see [`docs/llm-role.md`](../llm-role.md).
- Network services in the comparison core.
- Windows PowerShell 5.1 for the harness itself (scripts may support it; the CLI targets Python 3.12).
- Python 3.9–3.11 (3.12 is the baseline; supporting older versions is a v0.3 decision).

## 10. Open questions

| Question | Proposed answer |
|---|---|
| Is macOS a v0.1 gate? | No; add after the first platform bug |
| Is .NET a v0.1 worker or a v0.2 worker? | v0.1 if time allows; the protocol is proven by Python + Node first |
| Do we support Python 3.11? | No for v0.1; revisit if adoption demands it |
| Do we ship a container image? | v0.2, after the CLI is stable |
