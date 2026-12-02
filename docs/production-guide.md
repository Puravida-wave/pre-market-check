# From this repo to a production app

For the agent's owner and your engineering team. This guide takes the workshop repo to an agent that runs on your platform every trading day. The timings are a suggestion; the conditions between phases are not.

## What stays the same

- The engine: the checks, the seven states, the citation check and the scoring.
- `CLAUDE.md`, the `premarket-run` skill, the four specialists in `.claude/agents/`, `.claude/settings.json` and the hook in `.claude/hooks/guard.py`. The rules and checklist are unchanged apart from the scenario name (phase 2, step 5). Do not loosen any of them to make something run.
- The agent drafts and cannot send. A named person approves the exact text at step 12, and a person sends it.

## The path

```mermaid
flowchart LR
  P1["1. Agree the rules<br/>owner and desk"] -->|"no placeholder left"| P2["2. Connect the data<br/>engineering"]
  P2 -->|"a full day loads cleanly"| P3["3. Run beside the manual checks<br/>engineering and desk"]
  P3 -->|"usage alive, three clean runs on unseen days"| P4["4. Prove it and hand over<br/>owner"]
  P4 -->|"go-live decision"| PROD["Production"]
```

## Phase 1. Agree the rules (owner and desk, about two weeks)

1. In `agent.json`, replace every `EXAMPLE` value: the task it replaces, the time it takes today and the target after go-live, when it runs and by when it must be ready (`ready_by`), what happens if it is late (`if_late`), the reader and where the result lands for them (`delivered_to`), the decision it feeds, an owner and a different deputy. The production app is built from these lines.
2. In `config/thresholds.json`, set every limit to a desk-approved value. Each `_source` names who approved it and when.
3. In `config/routing.json`, put the real owners for each route, including brokers, ATI, Platform Support and forecasting support, with recheck times.
4. In `config/dependencies.json`, replace the placeholder map with the desk's own map of which systems depend on which.
5. In `evals/golden/`, write the expected findings for at least three real past days, before anyone runs the agent on them.

**Condition to move on:** `python3 -m premarket handover` lists no placeholder value and no unfilled line.

## Phase 2. Connect the data (engineering, about two weeks)

1. Build a daily job that writes today's 22 extracts into one folder, for example `inputs/live/`. Use the same file names and the same columns as `inputs/sample_day/`, so the loader and the checks run unchanged. Each file has a named owner and an expected arrival time.
2. Write the day's `context/` folder: `run_context.json` (which checks apply today), the shift handover and the release notes.
3. Generate `trading_hours.csv` each morning from your exchange calendar service rather than by hand.
4. Check each file on arrival: the header matches, it arrived on time and it has rows. A file that has not arrived stays missing; the engine reports it as missing evidence, never as zero.
5. Add `live`, in backticks like the other names, to the list of scenarios in four files: `CLAUDE.md`, `.claude/skills/premarket-run/SKILL.md`, and their copies that `lab workshop` puts back (`workshop/start/CLAUDE.md` and `workshop/start/.claude/skills/premarket-run/SKILL.md`). A person makes this change; the agent is not allowed to. The rules and checklist are unchanged apart from the scenario name. Then run `python3 -m unittest discover -s tests`: `tests/test_lab_reset.py` checks that `CLAUDE.md` and the skill name every folder under `inputs/`, and `tests/test_lab.py` checks that the copies in `workshop/start/` are the files in use.
6. Give the run a read-only service account for the extract location, keep secrets in your vault, and give the agent's environment no internet access.

**Condition to move on:** a complete day loads with `python3 -m premarket run live` and every file is accounted for.

## Phase 3. Run it beside the manual checks (engineering and desk, about two weeks)

1. Schedule one run per market at the times the job card gives in `runs_when` (about 60 minutes before each open), and alert as `if_late` says when a result is not ready by `ready_by`:
   - `./pm morning live`: the checks, then the agent, then the cite check, in order, stopping at the first one that fails;
   - or `python3 -m premarket schedule cron`, which prints one crontab line for each job of `config/schedule.json`. Each line runs
     `python3 -m premarket schedule now --job "<name>"`, and that runs the job's steps the same way.

   Start the agent only through these commands. They are the one runner the app uses too: it asks the switch in `config/flags.json`
   first, marks the run as one nobody watches, keeps it to this repo's own settings (not the machine's own Claude Code settings,
   helpers or connectors), refuses a Claude Code that is too old for the pinned models, and holds the model and the limits of the job
   card. A bare `claude -p` does none of that, so never put one in a scheduler. The switch fails closed: a flags file that is missing, or
   that does not say `"agent_enabled": true`, keeps the agent off, so a copy of this repo without `config/flags.json` starts nothing. Use no flag that loosens permissions; the repo's
   settings and hook stay in force.
2. Keep every run: archive `runs/live/` by date (evidence, findings, drafts, approvals, scorecard) where the desk and audit can open it.
3. Keep the record of each run: `runs/agent.log.jsonl` has one line for each run, with the models that served it and the Claude Code version. Add it to the archive step.
4. Put the approval step where the job card's `delivered_to` says, the tool the desk already uses. Show the draft's exact text, and record the decision with `python3 -m premarket approve live "<draft file>" --by "<name>"`, or add `--reject --note "<reason>"`. The agent is refused this command.
5. When a late file or a new alert arrives, run `./pm recheck live`. It reports only what changed.
6. The desk keeps doing its manual checks and compares them with the agent's output each morning.
7. Deciding each draft is the only daily human touch: approve it, or reject it with a reason. Code records each decision for the feedback loops ("After the session" in `README.md`).

**Condition to move on:** `python3 -m premarket usage` says alive, people act on what the agent writes, and the agent has had three clean runs on every answer-key line across several unseen days. An unseen day is one nobody tuned the agent on: `held_out` is one, and the desk adds more from real mornings.

## Phase 4. Prove it and hand over (owner, about two weeks)

1. Score the agent on the real past days from phase 1 and on the unseen days: `python3 -m premarket score <day>`. Every line must pass; there is no blended score. The go-live bar is three clean runs on every answer-key line across several unseen days, and then a period beside the manual check, in which the desk keeps its own checks and reads each morning's difference. The owner decides when the period is long enough.
2. Run `python3 -m premarket handover` and complete it. It lists what each of the 13 steps needs in production.
3. Take the agent's rules, limits, routing and approval step through your model risk review.
4. Agree an incident process: who can pause the schedule, and who is told when a run fails or is missed. Start from the job card's `if_late`.
5. The owner makes the go-live decision, then checks `python3 -m premarket usage --days 5` every week. A month after go-live, measure the minutes a person still spends each morning against the card's `target_minutes_after`.

## Changing it once it is live

- One change at a time, between runs, never during one. In Claude Code, `/extend-agent lesson` takes one miss from the score, proposes one change with its reason, and waits for a person to approve it.
- After any change, rerun the regression days and `held_out`. Keep the change only if no line of either score got worse.
- Before a model upgrade, rerun the regression days first.
- When the agent misses a new kind of finding, a person adds an expected answer for it, so every later score checks it.
- Still to build: collecting the decision records automatically into one lessons file that the next run reads, and running the between-runs loop on a schedule. Until then a person runs it by hand: in Claude Code, `/extend-agent lesson` walks through it.
- New checks, specialists and routes follow the recipes of `/extend-agent` in Claude Code and the samples in `examples/`.

## What not to do

- Do not loosen the permissions or edit the hook to make a run pass.
- Do not let the agent send messages or approve drafts.
- Do not replace the loader or any check with a model.
- Do not change limits, routing or expected findings to match what the agent produced.
