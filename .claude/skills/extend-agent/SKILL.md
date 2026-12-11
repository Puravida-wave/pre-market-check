---
name: extend-agent
description: House rules for extending this agent or building the next one in Claude Code - add a check, a helper, an owner (route) or an expected finding, teach the agent a lesson from its score, or start a new agent the same way. Use when someone asks to add to, change or extend the pre-market agent, or to build another agent like it.
argument-hint: "check | helper | route | expected finding | lesson | new agent"
---

# Extend the agent, the house way

Arguments: `$ARGUMENTS`

If `GUIDELINES.md` is in this project, read it first: it is the long form of these rules, with diagrams. If the arguments do not say what the person wants, ask which one: a check, a helper, a route, an expected finding, a lesson, or a new agent. Then follow the matching recipe below.

## Before any change

1. Say which workflow step the change touches and who does that step: **code** (lookups, calculations, comparisons, thresholds), **the agent** (reading language and judging it) or **a person** (deciding, approving, owning a rule). Arithmetic and comparisons always go in code, never in a prompt.
2. Explain the plan in five lines and wait for the person's OK.
3. Ask the person to predict what the next run will show.
4. Start from a sample: a file in `examples/` (listed in `examples/README.md`) or an existing file of the same kind. Keep its shape; do not invent a new one.

## Working with someone who does not write code

- One small change at a time: one file, one rule.
- Before each permission prompt, explain the change in plain words, line by line, and say which file it touches. If they say they do not understand it, change nothing and explain again.
- Never suggest accept-edits or "allow all". Never make something pass by changing a test, the config or an answer key.
- Remind them that `/diff` shows everything changed so far, that Esc twice or `/rewind` undoes your own edits, and that `git restore <file>` undoes anything else.

## What you may write here

The hook in `.claude/hooks/guard.py` lets you write only the borrow check and its test, the skill `.claude/skills/premarket-run/SKILL.md`, the four helpers in `.claude/agents/`, and your findings, pack and drafts under `runs/`. Config, answer keys, `CLAUDE.md`, settings, the hook, `workflow.json` and `agent.json` belong to people.

When a write is refused, that is the wall working. Do not look for a way round it. Show the person the exact change to make by hand, or the path, in lower case, they would add to `AGENT_CODE` or `AGENT_BRIEFS` in `.claude/hooks/guard.py`, in its copy in `workshop/start/.claude/hooks/`, and in `tests/test_guard_hook.py`, which checks what is refused. Never run a command that is a person's: `approve`, `confirm`, `set`, `schedule`, `score`, `judge`, `path`, `lab solve`, `lab workshop` and `lab example` (the list, and why, is section 9 of `docs/code-standards.md`), and never run git: saving and undoing a version is the person's step. Nobody but a person writes `memory/`, `feedback/`, `evals/`, a skill's `schema.json` and `examples/`, `.claude/agents/judge.md` or `config/flags.json`.

## Recipes

**Check.** Follow "How to add a check" in `docs/engine.md`: copy a file in `premarket/checks/`, set `CHECK_ID`, `NAME`, `SOP_STEP`, `STREAM` (one of the four streams), `FILES`, write `run(ctx)` with `ctx.table`, `row.evidence` and `ctx.threshold`, and pass `route="..."` to `make_item` for a named owner. An empty cell is `missing_evidence`, never zero. A person registers it in `premarket/checks/__init__.py`, puts its limit in `config/thresholds.json` with a `_source`, adds its id to `CHECK_IDS` and its states in `tests/acceptance.py`, updates the counts in `tests/test_steps.py`, and runs `python3 tests/make_golden.py`. Then `python3 -m premarket run worst_case` and `python3 -m unittest discover -s tests`.

**Helper.** One file in `.claude/agents/`, modelled on `systems-connectivity.md`: `name`, a `description` that says when to hand work over, `tools: Read, Grep, Glob`, `model: claude-sonnet-5-5` (a full model name, never `sonnet`), and a brief with what it is given (its slice, `runs/<day>/evidence/<stream>.json`), how to work, what to return (a finding per its skill's `schema.json`, with `suggested_route`, never an owner's name) and its boundaries. Helpers read and never write. It only gets work if a check's `STREAM` names it and a person adds that name to the list in step 8 of `.claude/skills/premarket-run/SKILL.md`, in `CLAUDE.md`, in its copy in `workshop/start/.claude/skills/premarket-run/`, and to the stream list in `tests/test_acceptance.py`.

**Route.** A person adds `"<key>": {"owner": "...", "recheck_minutes": N}` under `"routes"` in `config/routing.json`; the check passes `route="<key>"` to `make_item`, which stores it as `route_hint`. You never choose an owner.

**Expected finding.** A person writes it in `evals/golden/<day>.agent.json` before the run finishes. You cannot read that folder and must not ask what is in it.

**Lesson.** Between runs, never during one:
1. Ask the person to run `python3 -m premarket score <day>` (scoring is their test of your work, so the hook blocks it for you), then read the misses in `runs/<day>/scorecard.md`. Never read `held_out`'s score: that day stays unseen.
2. Add the reasons from rejected drafts in `runs/<day>/approvals.json` and the failures in `runs/<day>/citation_check.json`.
3. Propose one change to the skill or a helper's brief that would fix the top miss, with the reason, in five lines. Wait for a named person to approve it.
4. After the change, the person reruns the day and `held_out` and scores both. Keep it only if no line of either score got worse, even if the total went up. The person commits it or restores the old file.

**Production.** When asked to get it ready for your platform or for production: run `python3 -m premarket handover` and read `runs/handover.md` and the `production` field of each step in `workflow.json`. List for the person what is still `TO FILL`, every placeholder number in `config/`, and the gates still open: an owner and a deputy, three passing runs on `held_out`, `usage` saying alive. Do not change config, `workflow.json` or `agent.json` yourself. Deploying it is the team's Engineering work, on their own platform; the settings, the hook and the people at steps 13 and 14 go with it unchanged.

**New agent.** In a new folder, in this order: a job card (task, reader, decision, owner, deputy); the workflow as numbered steps marked code, agent or person; code for every calculation with limits in config; the seven states; a skill and read-only helpers; settings and a hook before the first run; three requests that must be refused; an answer key before the first run; a score line by line on a day it has never seen; an owner who checks usage a week later.

## After the change

Run what applies: `python3 -m premarket run <day>`, `python3 -m premarket cite <day>`, `python3 -m unittest discover -s tests`. Ask the person to run `python3 -m premarket score <day>`. Trace one row by hand with the person. Then say in three lines what changed, what a person still has to edit by hand, and the score before and after.
