# Code patterns and best practices

How code is written in this project. It is for the developers on the desk and for any coding agent that helps them: Claude Code, or another tool. Every pattern below has a working sample in `examples/`, and `tests/test_examples.py` runs those samples, so they work before you copy them. Copy a sample. Don't let an agent invent a new shape.

## Two kinds of agent work in this folder

| | The pre-market agent | The coding agent |
|---|---|---|
| What it does | Runs the morning checks: one lead agent and four helper agents that only read | Helps a person change the code, a helper or the checklist |
| Who starts it | The morning schedule, or a person typing `/premarket-run <day>` | A person, in Claude Code or another coding tool |
| Its directions | `CLAUDE.md` and `.claude/skills/premarket-run/SKILL.md` | `.claude/rules/coding.md` (Claude Code loads it by itself; another tool should read it first), and this page |
| What it may write | Its own outputs under `runs/<day>/` | Only the files on the guard's list in `.claude/hooks/guard.py`. Anything else is a person's edit |

Inside Claude Code the same guard checks both. In other coding tools the guard does not run, so a person reads every change.

## The patterns

### 1. A check: one calculation, in plain code

Sample: `examples/checks/check_17_alpha_strength_range.py`. Real one: `premarket/checks/check_03_borrow.py`.

- One file per check in `premarket/checks/`, named `check_NN_<what>.py`. The top of the file says `CHECK_ID`, `NAME`, `SOP_STEP` (the procedure step), `STREAM` (which helper looks into what it flags) and `FILES`.
- `run(ctx)` reads a table, reports what each row shows as `Facts(...)` (what is missing, what is wrong, what explains it) and returns items from `make_item(...)`. A check never picks a state.
- Code decides the state: the one ordered classifier in `premarket/states.py` turns the facts into one of the seven states, and the item records which rule fired. No model call and no network inside a check: the same inputs give the same states every time.
- An empty cell is `missing_evidence`, never zero. `row.number(...)` gives `None` for an empty cell, so test for `None` first.
- Write values into `observed` as the file has them (`row.get(...)`), not reformatted. The cite check looks for them in the file.
- Every item cites the row it judged: `row.evidence("Column")`.

```python
def run(ctx):
    full = ctx.threshold("alpha_status", "full_strength")   # the limit lives in config, never in the code
    source = ctx.source("alpha_status", "full_strength")    # where the limit comes from
    items = []
    for row in ctx.table("alpha_status_check.csv"):
        strength = row.number("AlphaStrength")              # an empty cell is None, never zero
        if strength is None:
            facts = Facts(missing=("the strength cell is empty",))
        elif strength < 0 or strength > full:
            facts = Facts(breaches=("strength is outside 0 to %s" % full,))
        else:
            facts = Facts()                                  # nothing missing, nothing wrong: the classifier says completed
        items.append(make_item(..., facts, ..., [row.evidence("AlphaStrength")], route=ROUTE))
    return items
```

### 2. A limit: in config, with where it comes from

Sample: `examples/config/threshold-example.json`.

Every number lives in `config/thresholds.json` with a `_source` that says who approved it and where it is written down. The check reads it with `ctx.threshold(section, key)` and shows `ctx.source(section, key)` on the item. A person edits this file. The agent can read it and never changes it.

### 3. An owner: a lookup, not a judgement

Sample: `examples/config/route-example.json`.

Who gets an escalation sits in `config/routing.json`. The check passes `route="my_route"` to `make_item` and the engine looks up the owner. A route missing from the table goes to the default owner. Never write a person's or a team's name in code.

### 4. A test for every rule, written first

Real ones: `tests/test_engine_fixes.py`.

- Write the test, run it, watch it fail, then change the code.
- Test on a temporary copy of a day, never on `inputs/`. The `EngineCase` pattern copies a day, edits one cell, runs the engine and checks that only the checks you meant to change did change.
- Test the edges the desk cares about: a blank, a zero, a value exactly on the limit, and one just past it.
- Run all of them with `python3 -m unittest discover -s tests`.

### 5. A helper agent: reads only

Sample: `examples/helpers/helper-template.md`. Real one: `.claude/agents/systems-connectivity.md`.

- `tools: Read, Grep, Glob` and nothing else. Leave the line out and the helper gets every tool.
- A `description` that tells the lead agent when to hand work over.
- A brief in four parts: what it is given, how to work, what to return, and its boundaries.
- Wiring it in (the stream list, the checklist, the tests) is a person's edit: in Claude Code, `/extend-agent helper` walks through it.

### 6. A skill: steps in desk words

Sample: `examples/skills/explain-finding/SKILL.md`.

Numbered steps a person on the desk could follow. Commands only from the engine's list. Read-only, unless a step says exactly which file it writes.

### 7. A right answer: written by a person, before the run

Sample: `examples/evals/expected-finding-example.json`.

The desk writes what the agent should find in `evals/golden/<day>.agent.json` before the run finishes. No agent reads or writes that folder.

## How to work with a coding agent

In short:

1. **Plan first.** Five lines, then wait for a person's OK.
2. **Failing test first.** Show it fail before any change.
3. **One small change, copied from a sample.** One file, one rule.
4. **Read the change.** `/diff`, then ask for it in plain words, line by line.
5. **Check it.** Run the tests and `python3 -m premarket run worst_case`, then trace one row by hand.
6. **Share it.** Commit on your own branch. A teammate reviews it with `docs/team-review.md`.

## Never

- Make something pass by changing a test, the config, the inputs or the right answers.
- Put a number in code, or let the model work one out.
- Call a model inside a check.
- Turn a blank into a zero, or drop a row the check could not judge.
- Write a finding without a file and a line.
- Widen what an agent may do: the settings, the guard, a `tools:` line. Those are a person's edits.
- Put client data, passwords or keys in a prompt, a file or a test.

## Done means

- [ ] `python3 -m unittest discover -s tests` passes.
- [ ] `python3 -m premarket run worst_case` shows the states you predicted, and an item's `rule` says why.
- [ ] A person read the change and traced one row by hand.
- [ ] A new limit has a `_source`. A new owner has a route.
- [ ] Nothing in config, inputs, right answers or tests changed just to make it pass.
