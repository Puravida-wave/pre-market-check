# The two SDK pieces

The morning is meant to run by itself: a schedule starts it, code runs every check, the agent investigates in the
background, and a person decides in the app. Nobody types a prompt. Two small pieces make that easier to run and
easier to use.

| Piece | What it is for | Who uses it |
|---|---|---|
| **The agent through the Agent SDK** | Python starts the agent for the morning, in the background, with the same rules and the same guard as before. | The scheduler, or you with `./pm agent --sdk`. |
| **The data SDK** | Anyone, or any tool, can pull the morning without opening the app: the markets, the items, the findings, the drafts and what waits for a person. | Desk tools, a dashboard, another agent, you with `./pm export`. |

Neither one decides anything. Approving, confirming and rejecting stay with a named person, in the app or with `./pm`.

## 1. The agent through the Agent SDK

Until now the agent started as `claude -p "/premarket-run practice"`, which is Claude Code on the command line. That
is still the default, and it still works the same. The new way starts the same agent from Python, through Anthropic's
Claude Agent SDK. It is the way for a system that runs every morning without a person at the keyboard.

### What you do

Install the package once (the DevPod does it for you, from `.devcontainer/post-create.sh`) and, if the SDK does not reuse your Claude
Code sign-in, set a key:

```
python3 -m pip install -e ".[sdk]"                       # the package needs Python 3.10 or later; the engine only 3.9
export ANTHROPIC_API_KEY=...                             # or the settings of your Bedrock or Vertex account
```

`./pm ready` says in a note whether the package is there. It is not a blocker: `./pm agent`, which is what the app uses, starts Claude
Code itself and needs no package. Whether the SDK reuses a signed-in Claude Code, without a key, is not confirmed in Anthropic's
documentation: the live check, `scripts/prove_runtime.py`, runs the command line way, which is the proven one.

Then start the agent the new way:

```
./pm agent practice --sdk           the agent investigates the practice morning
./pm recheck practice --sdk         after new files arrive: only what changed
./pm morning practice --sdk         run, agent and cite in one go
```

To make the scheduler start it this way every morning, add one line to `config/schedule.json`:

```
"agent_runtime": "sdk"
```

`"cli"` is the default (Claude Code on the command line). `./pm schedule show` says which one is in force. `./pm
schedule cron` prints the same choice in the crontab lines.

If the package is not installed, the command says exactly how to install it and what to set, and starts nothing. The
default way keeps working without the package.

### What is the same

It is the same agent. It runs the same skill (`/premarket-run`) in this folder, with `CLAUDE.md`, the settings, the
four helpers and the guard hook of this repo. It prints the same plain lines as `./pm agent`, and the app shows what
it does from the same activity log. Nothing it may write has changed: its findings, its pack and its drafts, nothing
else.

### What it adds

- **Nobody is asked.** A call that no rule allows is refused, not put to a person who is not there. The agent is
  never started in a mode that skips the rules.
- **The guard holds twice.** The settings run the guard hook before every call, as before. The runner also asks the same
  guard script about the same call from inside Python. There is one set of rules, and one script.
- **It cannot run away.** It stops at a number of turns, a number of minutes or a spending limit, which a person sets in
  the job card (`agent.json`, the `run` block). The agent cannot change the card: a person's yes is asked first, and a run
  nobody watches is refused. The runner and `claude -p` read the same block, so the command line and the SDK stop at the
  same limits, and both run the model the card names.
- **The stage is tight the same way for both.** `premarket/agent/run.py` holds it once: only the four named helpers (the
  built-in helpers are off), a helper cannot start a helper (depth 1), at most four helpers at once, no dynamic workflows, no
  forks, no automatic memory. The SDK gets it as `ClaudeAgentOptions.env` and `disallowed_tools`; `claude -p` gets it in its
  environment (`premarket/launch/headless.py`). The permissions are the same too: `agent_run.ALLOWED_TOOLS` is what the SDK passes as
  `allowed_tools` and `claude -p` as `--allowedTools`, both run in `dontAsk` mode, and both load the project's settings only
  (`setting_sources=["project"]`, `--setting-sources project`), so neither depends on what is in `~/.claude`. Variables in the project's `.claude/settings.json` wait until a person trusts the
  folder, so they are not relied on; the deny rules are in the settings too. Neither way is ever started in bare mode: it skips
  the hooks, so the guard would not run.
- **It can be switched off.** `"agent_enabled": false` in `config/flags.json`, which only a person changes, and it starts
  nothing: it says so and exits 0. `runs/<day>/agent_status.json` says what happened to the stage, in this shape and no other:
  `{"state": "ran" | "off" | "unavailable" | "over_budget" | "not_started", "reason": "<one plain sentence>", "at": "<UTC>"}`.
  The checks' findings go out whatever it says.
- **It keeps a record of what ran.** Each run adds one line to `runs/agent.log.jsonl`, for the command line too: the day, how
  long it took, how many turns, what it cost (Claude Code's own estimate, not a bill), and the models that served it, the
  Claude Code and SDK versions, the session, the limits and a fingerprint of the settings, hooks, skills and helpers it started
  with. `./pm export` shows the last one.
- **It says why it stopped.** Out of turns, out of money, an error, a missing key: each gets one plain sentence.

The agent cannot start any of this. The guard hook blocks `./pm`, the runner and the export for the agent, because they
start the agent or show answers that only a person may look at.

### The model and the limits

The job card, `agent.json`, has a `run` block: `"run": {"model": "claude-opus-5-5", "max_turns": 100, "max_minutes": 30, "max_budget_usd": 10}`.
The limits stop a run that goes wrong. They are not targets. The model is pinned so that a run does not depend on the
model each person has set in their own Claude Code.

| Setting | Default | What it means |
|---|---|---|
| `model` | claude-opus-5-5 | The model of the run, by its full name. A short name (`opus`) moves to a newer model over time, so `./pm ready` notes it. Needs Claude Code 2.1.280 or later (the helpers' `claude-sonnet-5-5`: 2.1.284). `--model` for `claude -p`, `model=` here. |
| `max_turns` | 100 | How many rounds of work one run may take. |
| `max_minutes` | 30 | How long one run may take. The runner stops the agent when the time is up and the run ends as a failure. |
| `max_budget_usd` | 10 | The most one run may spend, in US dollars, as the SDK estimates it. |

A run that goes over a limit ends with one plain sentence that says which one and where to raise it. A card with no `run`
block uses these defaults. A block that cannot be used (an unknown setting, a model name with a space) stops the run
before it starts, with exit code 2.

After the first real morning, look at its turns and cost with `./pm export practice` and set the numbers a little
above what a good morning costs.

## 2. The data SDK

Everything the app shows about a morning is in files under `runs/<day>/`. The data SDK reads them and gives you
typed values. It only reads: no write, no approval, nothing that changes a decision.

### For people: `./pm export`

```
./pm export practice            the morning in plain lines
./pm export practice --json     the same, as one JSON document for another tool
```

It shows the markets with their phase, the items by state, the findings, the drafts with their decision, what waits for
a person, the score if a person has scored the day, the last run of the agent through the SDK, and the next runs of the
schedule. A day with no run says so. The real command is `python3 -m premarket export practice [--json]`.

### In Python

```python
from premarket.sdk import Desk

desk = Desk()                                   # this repo, or Desk("/path/to/the/repo")
desk.waiting("practice")                        # the drafts to decide and the explanations to confirm
desk.items("practice", "discrepancy")           # the items the checks call a discrepancy
desk.findings("practice")[0].facts              # what the agent cites, each with its file and line
desk.morning("practice")                        # all of it in one value
```

| Call | What you get |
|---|---|
| `markets(day)` | Each market: `mic`, `region`, `phase`, `minutes_to_open`, open and close times. |
| `items(day, status=None)` and `items_by_status(day)` | Each item: its state, what was observed and expected, its owner and the file lines it rests on. The states are `completed`, `discrepancy`, `known_explanation`, `not_yet_due`, `not_applicable`, `missing_evidence`, `technical_failure`. |
| `findings(day)` | The agent's findings. `facts` are what it cites to a file and line. `guesses` are what it believes (`findings.json` calls them hypotheses). Each has its `sources`. |
| `drafts(day)` | Each draft: its owner, its text, its decision state (`waiting`, `changed`, `approved`, `rejected`), who decided and when, and why the approval gate is closed. |
| `explanations(day)` | The problems the agent explained away, each waiting for a person to confirm it. |
| `waiting(day)` | The names of the drafts to decide and the explanations to confirm. The same count as `./pm review` and the app. |
| `scorecard(day)` | The score lines, or `None` until a person has scored the day. |
| `next_runs()` | The next five runs of the schedule. None while nobody has set one (`config/schedule.json` is not there): the example's times are not runs. |
| `agent_runs(day)` | The runs of the agent through the SDK, with turns and estimated cost. |
| `morning(day)` | All of the above in one frozen value. `dataclasses.asdict` turns it into JSON. |

A day with no run gives empty lists. A day is a name like `practice`: letters, digits and underscore. It is never a
path. The agent cannot run the export or import this module, because the score is a person's test of the agent's work.

## For developers

- **Files.** `premarket/launch/agent_sdk.py` is the runner (`python3 -m premarket.launch.agent_sdk <day> [--recheck]`).
  `premarket/agent/run.py`, `premarket/agent/record.py` and `premarket/agent/stage.py` are shared with the command line: the
  limits and the stage, the record, and the switch with its status. `premarket/sdk.py` is the data SDK and the `export` command.
  The optional dependency is declared in `pyproject.toml`: `pip install -e ".[sdk]"` (for Python 3.10 and later only).
  `claude_agent_sdk` is imported in one function, so the engine still needs nothing, and the runner itself works on Python 3.9: it
  closes the SDK's stream by hand, not with `contextlib.aclosing`, which is 3.10.
- **Options.** The runner calls `claude_agent_sdk.query` with `cwd` set to the repo, `setting_sources=["project"]`, the
  `claude_code` system prompt preset, `permission_mode="dontAsk"`, an `allowed_tools` list that mirrors
  `.claude/settings.json` plus `Agent`, `Skill` and `Read(/**)`, and `model`, `max_turns` and
  `max_budget_usd` from the job card (the minutes are kept by the runner), `env` (the stage's environment) and `disallowed_tools`.
  A test keeps the list equal to the settings.
- **Reading stays in this folder.** `Read(/**)` is a rule anchored at the folder, so it allows every file in the repo and none outside it. A bare `Read`, `Grep` or `Glob` would allow any path on the machine. The permissions docs say a `Read(path)` rule also covers `Grep` and `Glob`, and that `Grep(path)`, `Glob(path)` and `Write(path)` rules match nothing, so there are none: `Edit(/runs/**)`, from the settings, covers every tool that writes.
- **Nobody watches.** It starts the agent with `PREMARKET_HEADLESS=1`, so the guard refuses any change to the borrow check, its test, the skill and the helpers' briefs and to the job card (which holds the run's model and limits), and it does not start at all when the guard hook does not answer the way Claude Code starts it (exit code 2, with the sentence `./pm ready` gives).
- **The guard.** `hooks={"PreToolUse": [HookMatcher(...)]}` runs `.claude/hooks/guard.py` as a child process for every
  call, with the same input and the same exit codes as the settings hook. A guard that cannot start or does not answer
  in 30 seconds refuses the call. Only the settings hook writes `runs/.activity.jsonl`, so a call is logged once.
- **Exit codes.** 0 finished, 1 the agent stopped with an error, 2 it could not start (a bad day, a missing skill or
  guard, a bad settings file), 127 the package is missing, 130 stopped by a person.
- **Reuse.** The data SDK builds on `premarket/days/reading.py` (`market_rows`, `check_rows`, `read_evidence`, `score_lines`, and
  the filters for what waits for a person), `premarket/schedule/schedule.py` (`next_to_run`), and `look` and `waiting_text` in the same reading file. The app
  and the SDK count the same way because they run the same code, and the SDK loads none of the app's HTTP server.
- **Tests.** `tests/unit/launch/test_agent_sdk.py` injects a fake `claude_agent_sdk` module and never installs the package, starts
  Claude Code or reads a key. `tests/unit/test_sdk.py` reads a temp copy of `docs/example-runs/practice`.
