# Handoff template

Copy this into the PR or the agent response. Keep it short; evidence over prose.

```markdown
# Handoff — <task or spec id>

## Delivery

- What was delivered, with paths.
- What was deliberately not delivered.

## Evidence

- Command:
- Environment:
- Output (real, not summarized):
- Test name and result:

## Decisions and assumptions

- Decision:
- Why:
- Assumption (if any):
- ADR link (if the decision is architectural):

## Open questions

- Question:
- Owner:
- What it blocks:

## Next step

- The smallest next action, with the acceptance criterion it advances.

## Evidence log entry

- Date:
- Spec:
- Criteria covered:
- Artifact:
```

## Rules

- A claim without a command, a path or a test name is not evidence.
- Do not paste a subagent's output unread. Verify it first.
- If a criterion is not covered, say so; do not imply coverage.
