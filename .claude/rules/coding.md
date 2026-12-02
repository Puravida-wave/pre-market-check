---
paths:
  - "premarket/**/*.py"
  - "tests/**/*.py"
  - "examples/**"
  - ".claude/agents/**/*.md"
  - ".claude/skills/**/*.md"
---

# Directions for the coding agent

These apply when you help a person change this project's code, a helper or a skill. You are not running the morning checks here. The patterns, with samples to copy, are in `docs/code-patterns.md`. A person wrote these directions; you never change this file.

## Before you change anything

1. Say the plan in five lines and wait for the person's OK.
2. Name the sample in `examples/` or the existing file whose shape you will copy.
3. Write the failing test first, run it, and show that it fails.

## While you change it

- One file and one rule per change.
- Code decides the state. No model call and no network inside a check.
- Limits come from `config/thresholds.json` through `ctx.threshold(...)`. Owners come from `config/routing.json` through `route=...`. Never put a number or a person's name in code.
- An empty cell is `missing_evidence`, never zero.
- Every item cites the row it judged with `row.evidence(...)`, and `observed` copies values as the file has them.
- A helper gets `tools: Read, Grep, Glob` and nothing else.
- Use `python3`, not `python`.

## After the change

- Run `python3 -m unittest discover -s tests` and `python3 -m premarket run worst_case`.
- Say what changed in plain words, and which states moved.
- Ask the person to read the change and trace one row by hand.

## Never

- Change a test, the config, the inputs, `evals/`, `agent.json`, `CLAUDE.md`, the settings or the guard to make something pass or to get more access.
- Read `evals/golden/` or `workshop/finished/`.
- Look for another way when the guard blocks you. Stop, and say which file a person needs to edit and why.
