# Evidence

This directory holds the proof for every acceptance criterion. A criterion is `done` only when its evidence
file exists and contains a real command and a real output.

## Naming

| Kind | Path |
|---|---|
| Acceptance criterion | `docs/evidence/AC-001-01.md` |
| Risk review | `docs/evidence/RISK-2026-11-21.md` |
| AI-assisted change | `docs/evidence/ai/001-topic.md` |
| Release | `docs/evidence/release-v0.1.md` |

## Format

````markdown
# AC-001-01 — Init scaffolds a runnable project

- Date: 2026-11-21
- Spec: SPEC-001
- Environment: Windows 11, Python 3.12.4, Node 22.11.0
- Command: `parity init demo && cd demo && parity run`

## Output

```text
<paste the real output here>
```

## Verdict

PASS — three cases, two workers, exit 0.

## Notes

- What was surprising.
- What was not covered.
````

## Rules

- Paste the real output. Do not summarize it into a claim.
- Include the OS and runtime versions; a Windows-only pass is not a cross-platform pass.
- Redact secrets and private paths, but keep the shape of the output.
- If a command fails, keep the failure. A red evidence file is more useful than a deleted one.
- An AI-assisted change gets its own note under `ai/`, with what was validated and what was rejected.
