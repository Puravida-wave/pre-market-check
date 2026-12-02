# Samples to copy

Copy a sample; don't let Claude invent the shape. How to use each one is in `docs/code-patterns.md`, and the rules a reviewer holds every change to are in `docs/code-standards.md`. `tests/test_examples.py` runs the sample check on the real days and checks the shape of the other samples, so each one works before you copy it. None of them is switched on: each does nothing until a person puts it in place.

| Sample | What it shows | Goes to | Who puts it there |
|---|---|---|---|
| `checks/check_17_alpha_strength_range.py` | A complete check: the file read as text, an empty cell as missing evidence, a state per row in plain code, the limit from config with its source, every row cited | `premarket/checks/` | A person, or Claude once a person has added the path to the hook's list. Then the registry and the tests: `/extend-agent check` in Claude Code |
| `config/threshold-example.json` | A limit with its `_source`: who set it, when and why | `config/thresholds.json` | A person |
| `config/route-example.json` | An owner for an escalation: a team, never a person's name | inside `"routes"` in `config/routing.json` | A person |
| `helpers/helper-template.md` | A helper that can only read, suggests a route and never an owner, and returns one JSON block | `.claude/agents/<name>.md` | A person, then wire it in: `/extend-agent helper` in Claude Code |
| `skills/explain-finding/` | A small read-only skill: `SKILL.md` (the steps), `schema.json` (the shape of its answer as data) and `examples/` (one finished answer that cites real rows) | `.claude/skills/explain-finding/` | A person, then type `/explain-finding <day> <finding id>` |
| `evals/expected-finding-example.json` | One answer key: an expected finding and an expected review | `evals/golden/<day>.agent.json` | The desk person, before the run finishes |

The finished files of two of the workshop's chapters are in `workshop/finished/chapter-3/` (the borrow rule and its test) and `workshop/finished/chapter-4/` (the helper's brief), and they are tested too. The workshop starts with them in place, and a person puts them back with `python3 -m premarket lab solve 3` or `lab solve 4`; the agent is not allowed to read them.

## Asking Claude to use a sample

> Use `examples/checks/check_17_alpha_strength_range.py` as the pattern for a new check that flags <your rule>. Same structure: the limit read from `config/thresholds.json` with its source, an empty cell as missing evidence, every row cited. Explain the plan in five lines and wait for my OK. Then show me a failing test, then the change.
