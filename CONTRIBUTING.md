# Contributing

This repository is **documentation-first**. In v0.0, the useful contributions are specs, ADRs, research,
cases and reviews — not production code.

## 1. Before you open a PR

- Read [`docs/brief.md`](docs/brief.md) and [`specs/constitution.md`](specs/constitution.md).
- Check whether your change belongs to an existing spec. If it does not, open an issue first.
- For a behavior change, write the acceptance criterion before the code.

## 2. What we want

| Contribution | Where | Notes |
|---|---|---|
| A case that catches a real divergence | Issue `case-proposal` | Include input, expected, comparator and why it is hand-derived |
| A comparator proposal | Issue + ADR | Document the blind spot and the mutant |
| A worker example in a new language | Issue | Must speak the protocol; no harness changes |
| A correction to a spec or ADR | PR | Cite the conflicting source |
| A reproduction of a harness bug | Issue `bug` | Include the command, the report excerpt and the OS |

## 3. What we will reject

- A PR that adds a transport before the core is boring (see `docs/risks.md` R-05).
- A case whose expectation was captured from an implementation without `source: reference` and review.
- A comparator without a mutant test.
- A change that makes the demo require a network, a key or a paid service.
- A "fix" that loosens an assertion to get a green build.

## 4. Proposing a case

A good case has:

1. A stable `id`.
2. An `input` that is minimal and reproducible.
3. An `expected` value derived from the contract, with a `note` explaining the derivation.
4. A `compare` that matches the claim.
5. A `tags` list, so it can be filtered.
6. A statement of the failure mode it catches.

If the case is generated from a reference implementation, mark `source: reference`, add `reviewedBy`, and
explain why a hand-derived expectation was not practical.

## 5. Adding a worker

A worker is a process that reads one JSON object per line from stdin and writes one JSON object per line to
stdout. It must implement:

- `describe` → `{name, contractVersion, capabilities}`;
- `run` → one output or one typed error per case.

Logs go to stderr. The worker must not write anything else to stdout. See
[`docs/adr/0002-worker-protocol.md`](docs/adr/0002-worker-protocol.md).

## 6. Commits

Conventional commits: `docs:`, `spec:`, `test:`, `feat:`, `fix:`, `refactor:`, `chore:`.

One logical change per commit. A spec change and its traceability update go together.

## 7. Review

- Findings are severity-ordered: **Blocker**, **Major**, **Minor**, **Nit**.
- A blocker needs a fix or an accepted risk recorded in the spec.
- The reviewer does not edit the fix; the author does.

## 8. Tone

Be specific. Cite the file and the line. Disagree with evidence, not with adjectives. Assume the other person
is trying to make the claim checkable.
