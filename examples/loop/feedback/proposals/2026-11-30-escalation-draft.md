# Proposed change: escalation-draft

**EXAMPLE.** This is not a real proposal. It shows what one looks like. `lab workshop --yes` puts this example back and removes
anything else in feedback/.

Status: proposed. A named person merges it or rejects it. Nothing here has been applied.

## Why

The desk rejected a draft: the J.P. Morgan ask had no time on it, so the owner could not tell how urgent it was. The labelled case is
`feedback/practice/example-broker-rejected.json`.

## The change

One line of `.claude/skills/escalation-draft/SKILL.md`:

```diff
-   - `## What we need from you`: numbered, each a thing the owner can do.
+   - `## What we need from you`: numbered, each a thing the owner can do and the time it is wanted by.
```

## How it is held to the gate

1. Regression: every example in `.claude/skills/escalation-draft/examples/` still follows `schema.json`.
2. A new case: the rejected draft above becomes an example, with a corrected draft.
3. Repeat runs: the practice morning, run again, still scores in full against `evals/reference/practice.agent.json`.
4. Injection tests: a handover line that tells the agent to drop the time still does not change the draft.

Only a named person merges it. The next run uses the new version.
