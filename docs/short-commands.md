# Short commands

`./pm` is a short name for each real command in this repo. Type `./pm` on its own to see the menu.
On Windows, type `pm`. It needs nothing installed.

Every shortcut prints the real command before it runs it:

```
Running: python3 -m premarket run practice
```

So you learn the real command by using the short one. Nothing here is new behaviour. The checks, the
cite check, the approval gate and the guard hook are the ones the repo already has.

## The day

Every command works on `practice`, the workshop's morning and the one the app shows, when you name no day. Name another day
after the command, or with `--day`:

```
./pm run sample_day
./pm approve Broker.md --by "Ana Silva"                     the practice morning
./pm approve Broker.md --by "Ana Silva" --day worst_case    another day
```

A day is a name like `practice`: letters, digits and underscore. It is never a path.

## The shortcuts

### Start

| Shortcut | What it does | The full command |
|---|---|---|
| `./pm start [--real] [--day D]` | Starts Practice (the workshop app) and the desk dashboard together, and opens the dashboard's first page in your browser: it asks where you want to work. Two addresses are printed, one for each. Without `--real` the dashboard works on a throwaway copy, and nothing you press reaches the repo. With `--real` what you decide goes on the repo's own record. `--port` is the dashboard's port. Ctrl+C, a kill or a closed terminal stops both, and no copy is left. It builds the page first, and prints the build command, when `app/frontend/dist/index.html` is missing or older than the page's sources (`src/`, `index.html`, `package.json`, the Vite config); without Node.js it starts with the build there is, or says to install Node.js when there is none. | `python3 -m premarket start`, after `PYTHONPATH=app/backend:. python3 -m desk_dev.build` (which runs `cd app/frontend && npm run build`) when the page is stale |
| `./pm app` | Opens the app in your browser. Ctrl+C stops it. | `python3 -m premarket app` |
| `./pm dashboard [--real] [--day D]` | Opens the desk dashboard in your browser: the morning, the logs and what the desk said. Without `--real` it works on a throwaway copy, and nothing you press reaches the repo. With `--real` what you decide goes on the repo's own record. Ctrl+C stops it. | `python3 -m premarket dashboard` |
| `./pm dev [--real] [--day D]` | For building the App: starts the App's server, which restarts when a Python file is written, and the page's dev server together in this terminal, each line starting `[api]` or `[web]`, and prints the address to open (`http://127.0.0.1:5180`). The ports are 8810 for the server (`DESK_API_PORT`) and 5180 for the page (`DESK_DEV_PORT`); it never uses 8800 or 8765, and a port that is taken is refused with a sentence, not moved. It checks Python's packages, Node.js, npm and the page's packages first, and if one is missing it says the command to run and starts nothing. Without `--real` the App works on a throwaway copy. Ctrl+C or a kill stops both; if one stops on its own, the other is stopped and it ends with the reason. On macOS and Linux; Windows is not supported, and it says so. | `PYTHONPATH=app/backend:. python3 -m desk_dev` |
| `./pm ready` | Says whether this laptop is set for the session: Python, Claude Code and its version (2.1.284 or later, because the pinned models need it; an older one gets the installer command to run, and nothing is installed), whether it is signed in (`claude auth status`, no model call), the model the job card pins for a run, the guard hook, and the practice morning. Changes nothing. | `python3 -m premarket ready` |

### Run the morning

| Shortcut | What it does | The full command |
|---|---|---|
| `./pm morning [day] [--sdk]` | Runs, then the agent, then the cite check. Stops at the first problem and says which step and what to do. Ends with what waits for a person. | the three commands below, in order |
| `./pm run [day] [--at HH:MM]` | The code runs every check and writes the evidence sheet. With `--at`, every market is judged at that time of day. | `python3 -m premarket run <day> [--at HH:MM]` |
| `./pm naive [day]` | The one-script alert check from the desk's notebook. It says London is ready, or shows the alerts it matched. It does not say what it read. | `python3 -m premarket naive <day>` |
| `./pm clocks [day]` | Is each market's session on its own clock, summer time included, and does every time in the day's files say its time zone? Only reads. Exits 1 when anything differs, is not checked or has no zone. | `python3 -m premarket clocks <day>` |
| `./pm agent [day] [--sdk]` | The agent investigates and writes its findings and drafts. Between 2 and 15 minutes. Ctrl+C stops it. With `--sdk`, Python starts it through the Claude Agent SDK instead of Claude Code (see `docs/sdk.md`). | `claude -p "/premarket-run <day>" --output-format stream-json --verbose --setting-sources project --strict-mcp-config --permission-mode dontAsk --allowedTools ... --model claude-opus-5-5 --max-turns 100 --max-budget-usd 10` (the project's settings only, no connector the project did not name and nothing that no rule allows; the model and the limits are the job card's; `./pm agent` prints the whole command), or with `--sdk` `python3 -m premarket.launch.agent_sdk <day>` |
| `./pm cite [day]` | Code checks every quote in the findings against the files. | `python3 -m premarket cite <day>` |
| `./pm recheck [day] [--sdk]` | After new files arrive, the agent runs again and reads only what changed. | `claude -p "/premarket-run recheck <day>" --output-format stream-json --verbose --setting-sources project --strict-mcp-config --permission-mode dontAsk --allowedTools ... --model claude-opus-5-5 --max-turns 100 --max-budget-usd 10`, or with `--sdk` `python3 -m premarket.launch.agent_sdk <day> --recheck` |

### One clock for every market

A day whose `context/run_context.json` has `"clock_utc": "07:45"` is judged at that time of day on its
trading date: every market, instead of each at its own capture time. The practice morning has it.
`--at HH:MM` (24 hour, UTC) overrides it for one run:

```
./pm run practice               every market at 07:45
./pm run practice --at 14:15    every market at 14:15: New York is 15 minutes from its open
```

At 07:45 the order router of the US engine (ENG-003) is down but **not yet due**, because New York opens at
14:30. At 14:15 the same router is a blocking discrepancy for ATI. `python3 -m premarket recheck practice
--at 14:15` lists exactly that change since the run before. A cite check or a score of the day is judged at
the time the run on record was given, so the answers you write for 07:45 are scored against 07:45, and a cite check
after `run practice --at 14:15` does not take the evidence back to 07:45.

The scheduler tells a job on a day like this one its own time: the 13:30 New York job runs with `PREMARKET_AT=13:30`, and
`run` and `recheck` take that as the `--at` they were not given. It is how the agent's own `recheck practice` sees New
York due at 13:30 although the agent can pass no flag. Nothing sets it by hand.

`./pm agent` starts your own Claude Code in this folder. The repo's rules and the guard hook stay in
force. No flag loosens them. The output is shown as plain lines: what the agent says, and what it
reads, writes and runs. If Claude Code is not on this machine, it says so and nothing starts.

The model and the limits of a run are in the job card, `agent.json`, under `run`: `{"model": "claude-opus-5-5", "max_turns": 100,
"max_minutes": 30, "max_budget_usd": 10}`. The model is a full name, because a short one (`opus`) moves to a newer model over
time; the four helpers are pinned the same way (`model: claude-sonnet-5-5` in each file of `.claude/agents/`) and need a Claude Code
of 2.1.284 or later, which `./pm ready` checks. `./pm agent` adds the model and the limits to the command it prints, so a run does
not depend on the model set in your own Claude Code, and it does not go on for ever: a run that goes over a limit ends as a
failure and says which limit and where to raise it. The agent is started as a run nobody watches, so it does not start when the
guard hook or the stop check does not hold (`./pm ready` says why), and it cannot change the job card.

Every way of starting the agent keeps the stage tight the same way, from `premarket/agent/run.py`: only the four named helpers (the
built-in ones are off), a helper cannot start a helper, at most four helpers work at once, no dynamic workflows, no forks, and
Claude Code's automatic memory is off. They are passed in the environment of the run, not left to the project's settings, which
wait until a person trusts the folder, and the same deny rules are in `.claude/settings.json`. The agent is never started in bare
mode: it would skip the hooks, and the guard with them.

One setting turns the whole agent stage off: `"agent_enabled": false` in `config/flags.json`, which only a person changes. Then
`./pm agent`, the app, the schedule and `--sdk` start nothing and say so, `runs/<day>/agent_status.json` says `off`, and the
checks' findings still go out, marked as not looked into yet. The same file says `ran`, `unavailable` (Claude Code is not there, is
signed out or failed), `over_budget` (a limit was reached) or `not_started`, in one plain sentence.

Each run adds a line to `runs/agent.log.jsonl`: the models that served it, the Claude Code and SDK versions, the session, the
estimated cost, the limits and a fingerprint of the settings, the hooks, the skills and the helpers it started with.

`./pm agent --sdk` starts the same agent from Python through the Claude Agent SDK. It needs the package
(`python3 -m pip install -e ".[sdk]"`, Python 3.10 or later; the DevPod installs it) and, unless the SDK reuses your Claude Code
sign-in, `ANTHROPIC_API_KEY` (or your Bedrock or Vertex settings). Without the package it says so and starts nothing; `./pm ready`
notes whether it is there. The rules and the guard hook are the same. `docs/sdk.md` explains it in plain words.

### A person decides

| Shortcut | What it does | The full command |
|---|---|---|
| `./pm review [day]` | Lists the drafts with their decision, says for each whether the approval gate is open, and lists the explanations the agent gave that a person must confirm. A reason that holds only some drafts names them. Only looks. | none: it reads `runs/<day>/` |
| `./pm confirm ITEM --by NAME` | Your word that the agent's explanation of a problem is right. Without `ITEM` it lists them. | `python3 -m premarket confirm <day> <item> --by NAME` |
| `./pm approve DRAFT --by NAME` | Approves the exact text of a draft. Nothing is sent. | `python3 -m premarket approve <day> <draft> --by NAME` |
| `./pm reject DRAFT --by NAME --why "reason"` | Rejects a draft and keeps the reason. Always allowed. | `python3 -m premarket approve <day> <draft> --by NAME --reject --note "reason"` |
| `./pm set KEY VALUE --by NAME [--why "reason"]` | Sets a limit the desk owns, under your name. | `python3 -m premarket set KEY VALUE --by NAME [--why "reason"]` |
| `./pm skill accept SKILL --because PROPOSAL --by NAME` | After you have changed a skill by hand: runs the eval gate, and only when it passes records the skill's new version in `runs/skill_versions.jsonl`, with the proposal, what the tests said, your name and your role. It refuses when nothing changed since the version accepted last, and when you have not said who you are in the app (Step 0). Any person saved there may accept: `config/desk.json` gives no role a permission for it. | `python3 -m premarket skill accept SKILL --because PROPOSAL --by NAME` |
| `./pm skill versions [SKILL]` | Lists the accepted versions of a skill (of every skill without a name), newest first, and marks the version the files have now, or says they are not accepted yet. Only looks. | `python3 -m premarket skill versions [SKILL]` |

Deciding is always a person's step:

- `--by` is required. Put your own name. The word `NAME` is refused.
- Nothing here makes up a name. The agent cannot run `./pm` at all: the guard hook blocks it.
- The gate stays closed until the cite check has passed on the files as they are now, and a person has
  confirmed every explanation. `./pm review` says which.
- When the cite check says the findings are out of date (a setting moved after the agents wrote, and
  nothing is wrong), the gate closes only for a draft that carries something out of date: its owner is
  an owner of an out-of-date finding or a newly flagged item, or it names one of them, quotes a figure
  from their rows or cites one of those rows. That draft says what is out of date in it. The other drafts can be decided. Whenever
  that cannot be shown for every draft, every draft is held. A failed check holds every draft.
- Draft names with spaces need quotes: `./pm approve "Financing & Stock Loan.md" --by Ana`.

### The limits the desk owns

`./pm set` changes one of two things, and writes who set it, when (UTC) and why next to the value, in the
`_source` line the file already keeps for it:

| Key | What it is | Where it lives |
|---|---|---|
| `borrow.min_approval_ratio` | The lowest share of a borrow request the desk accepts: a number above 0 and up to 1, like `0.85`, or `none` to leave it unset. It starts unset: with no limit a partial approval has no verdict, and J.P. Morgan's 0.80 is missing evidence, "No limit set, no verdict." | `config/thresholds.json`, `borrow` |
| `recheck.<route>` | Minutes before the system looks at that route again: a whole number from 1 to 120. `recheck.borrow_broker_side` is how long before UBS is looked at again. | `config/routing.json`, `routes.<route>.recheck_minutes` |

```
./pm set borrow.min_approval_ratio 0.85 --by "Ana Silva" --why "the room's number"
./pm set borrow.min_approval_ratio none --by "Ana Silva"
./pm set recheck.borrow_broker_side 10 --by "Ana Silva"
```

A name is required, and `NAME` and `Your name` are refused, as for `approve`. The agent cannot run it: the guard
hook blocks it with "The limits belong to the desk. A person sets them with ./pm set." Setting a limit
changes `config/`, so the approval gate closes until the cite check runs again. After that check, only the
drafts that carry a finding the new limit touches stay held.

In the app, the daily view (Today, "Waiting for you") shows the same drafts and explanations, and a person decides there.
The limits are set in the app too, on the same endpoint.

### Check quality

| Shortcut | What it does | The full command |
|---|---|---|
| `./pm score [day]` | Marks the engine and the agent against the answer key. A line whose finding the day's cite check lists as out of date is marked "out of date, not a miss" and counted apart, with the setting that moved. | `python3 -m premarket score <day>` |
| `./pm judge [day]` | A second opinion reads each draft and marks how it reads (sourcing, labels, owner), never its numbers, states or owners. It is defined in `.claude/agents/judge.md` (a pinned model) and runs on the Claude Code you are signed in to: no API key. It writes `judge.md` and `judge.json` for the day and `drafts/<owner>.marks.json` beside each draft. A low mark holds the wording, never the finding. | `python3 -m premarket judge <day>` |
| `./pm path [day]` | Checks from the agent's action log whether it took the right path. It judges the day's agent run on record (the saved run, or the newest run of the day in `runs/agent.log.jsonl`), not a session of yours that named the day later, and says which. With no run on record it judges the latest session that worked on the day, and says so. | `python3 -m premarket path <day>` |

Chapter 7 of the workshop, Right every time, and the app use these at three levels: the whole morning
(`./pm score`), each message (`./pm cite` and `./pm judge`) and each step (`./pm path`). Watching it
live uses `./pm usage` and `./pm schedule status`, below.

### The facilitator's commands

`lab workshop`, `lab solve` and `lab example` have no short name. If you are stuck, ask whoever runs the session.

`python3 -m premarket lab workshop` puts the repo in the state the workshop starts from: everything is built, the approval-ratio
rule of chapter 3 and its test included. The room writes the answer key and the next actions. The borrow limit is empty and its route is
in the routing table. The job card is empty (the app's Step 0 puts your name and role on it), and all four helpers are finished
and read-only, so the full run can start at the end of the first chapter. The Chief's files (`CLAUDE.md`, the skill, the hook and the
settings) are put in place finished. It prints what it changed, and run again it changes nothing. A file that is somebody's own work
is not replaced without `--yes`. With `--yes` it is the reset between two groups: it also removes what the last group
left (everything in `runs/`, the answer key, `config/schedule.json`) and puts the practice borrow data back.
`lab solve 3` puts the finished rule and its test in place, `lab solve 4` the finished helper brief, and `lab example` loads the
finished example run when an agent run is not done in time.

One `lab` command is yours, and it has no short name either. `python3 -m premarket lab unbuild 3` takes the finished borrow rule
out again, so you can build it by hand with the prompt of "Ask for the plan first": it puts the borrow check without the rule in
place and removes the rule's test. A file you have changed is not replaced or removed without `--yes`. `lab solve 3` puts the
finished rule back.

### Keep it alive

| Shortcut | What it does | The full command |
|---|---|---|
| `./pm usage` | Is the agent alive, dormant or never used? | `python3 -m premarket usage` |
| `./pm handover` | Writes the note for the people who run it for real. | `python3 -m premarket handover` |
| `./pm schedule ...` | The local scheduler, below. | `python3 -m premarket schedule ...` |
| `./pm export [day] [--json]` | Pulls the morning for other tools: the markets, the items, the findings, the drafts, what waits for a person, the score, the last run of the agent through the SDK and the next runs. Only reads. With `--json` it is one JSON document. | `python3 -m premarket export <day> [--json]` |
| `./pm history sync` | Adds to the history database what `runs/`, `memory/` and `config/` hold now, and a receipt of each notes file (never what a note says), and says how many rows it added. Run again, it adds nothing. A person's tool: the agent cannot run it. | `python3 -m premarket history sync` |
| `./pm history verify` | Says "History intact: N rows.", or the first row where the history breaks, and exits 1. | `python3 -m premarket history verify` |
| `./pm history seal` | Writes the rows added since the last seal to a new file that is never changed, to be copied to write-once storage. | `python3 -m premarket history seal` |

### The history

`./pm history sync|verify|seal` keep the app's records in a database that only takes new rows. `./pm run`, `recheck`, `approve`,
`confirm`, `set` and `skill accept`, and every job of the scheduler, add what they wrote to the history when they are done, so a person does not have to. The files under `runs/` stay as they are. The history is a second copy that the database refuses to change: it
takes new rows only, each row holds the fingerprint of the row before it, and a record that a re-run rewrote is added again as
a new row that says which row it stands in for. It never holds the client's own rows, only the receipt for each file read and its
fingerprint. If the history cannot be updated, the command says so on its own error line, still gives its own result, and
`./pm history sync` catches up once it is put right. Where it lives is `config/history.json`. How it is kept for years, and how it
moves to the firm's own database, is in `docs/production-guide.md`.

```
./pm history sync       Added 20 rows to the history (read receipts 2, runs 1, flags 2, ...). It now holds 20 rows.
./pm history verify     History intact: 20 rows.
./pm history seal       Sealed rows 1 to 20 (20 rows) in history/sealed/0000000001-0000000020.jsonl. The file is never
                        changed: copy it to write-once storage.
```

`./pm help NAME` shows the full command and one line on what it does. A word it does not know gets the
menu and a "did you mean".

## The scheduler

The scheduler runs the morning by itself at set times, on your own machine. It is step 1 of the
workflow, the start (the scheduler, or a named person), so the agent runs without anyone remembering to start it.

### Set the times

The times live in `config/schedule.json`. Copy `config/schedule.example.json` to that name and
change the copy, or set them in the app: it writes the same file, after the same checks. Until you do, the
example is read, and every command says so. The example is the practice morning: a London job at 07:00 that
runs, runs the agent and cites, and a New York job at 13:30 that rechecks.

```json
{
  "day": "practice",
  "timezone": "UTC",
  "weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri"],
  "jobs": [
    {"name": "London", "at": "07:00", "steps": ["run", "agent", "cite"]},
    {"name": "New York", "at": "13:30", "steps": ["recheck"]}
  ],
  "late_after_minutes": 20,
  "judge_after_cite": false,
  "agent_runtime": "cli"
}
```

- `at` is 24 hour, in the time zone named in `timezone`. Names like `Europe/London` work, and so does `UTC`.
- A job is a list of steps: `run`, `agent`, `cite`, `recheck`, `judge`. They run in order.
- `judge_after_cite: true` adds the judge after the cite step of every job that has one.
- `agent_runtime` says how the `agent` and `recheck` steps start the agent: `"cli"` (the default) is Claude Code on the
  command line, `"sdk"` is Python through the Claude Agent SDK (`docs/sdk.md`). `./pm schedule show` says which.
- A mistake gets a plain message that names the job and the setting. Every mistake is listed at once.

Changing a file in `config/` closes the approval gate until the cite check runs again, because the gate
fingerprints that folder. After you change the times, run `./pm cite` before you approve anything.

### The commands

| Command | What it does |
|---|---|
| `./pm schedule show` | The jobs, and the next five run times. |
| `./pm schedule now [--job NAME]` | Runs one job once, now. Without `--job`, the first job. |
| `./pm schedule start` | Stays open in this terminal and runs each job at its time. Ctrl+C stops it. |
| `./pm schedule status` | The last 10 runs with their outcome and how long they took, and the next run. |
| `./pm schedule cron` | Prints the crontab lines for the same jobs. Only prints. |

### What it does

- A job runs its steps in order. At the first step that fails, it stops and skips the rest of that job.
  The next job still runs at its time.
- A job ends by listing what waits for a person: how many drafts to decide and how many explanations to
  confirm.
- Each run adds one line to `runs/schedule.log.jsonl`:

```json
{"job": "London", "day": "practice", "started_at": "2026-11-23T07:00:00Z",
 "finished_at": "2026-11-23T07:14:35Z",
 "steps": [{"step": "run", "exit_code": 0, "seconds": 2.1}, {"step": "agent", "exit_code": 0, "seconds": 871.0},
           {"step": "cite", "exit_code": 0, "seconds": 1.4}],
 "outcome": "done", "waiting": {"drafts": 2, "to_confirm": 1},
 "trigger": "schedule", "scheduled_for": "2026-11-23T07:00:00Z"}
```

The outcome is `done`, `failed` or `missed`. The last two keys are extra: `trigger` is `schedule` or
`now`, and a missed or failed run may carry a `note`.

### What it never does

- It never approves, confirms, rejects or sends anything. A person decides. A job cannot even be set up
  to try: `approve` and `confirm` are not steps.
- It never installs anything. No crontab, no launchd, no task scheduler. `cron` only prints.
- It never runs a job late. If the machine was asleep and a job's time passed by more than
  `late_after_minutes`, the job is logged as `missed` and left alone. The message says so, and says how to
  run it by hand.
- It never starts a second copy. `runs/schedule.lock` holds the process number of the one that is running.
  A lock left by a process that is gone is cleaned up with a message. If you are sure none is running and
  the lock stays, delete the file.
- It does not run jobs that were due before you started it. Starting it at 10:00 does not run the 06:00
  job, and does not call it missed.
- The agent cannot start it, and cannot change when it runs. The guard hook blocks `schedule`, as it blocks
  `approve`, and blocks any write to `config/schedule.json` with "When it runs is the desk's decision."

### Production

On a desk's own machine, `./pm schedule start` is enough. In production the same steps sit in the team's
own scheduler: one entry for each market about 60 minutes before its open, and one after it.

`./pm schedule cron` prints one line for each job at your times, and what to put where. Each line runs
`python3 -m premarket schedule now --job "<name>"`, so the job's steps go through the same runner as `./pm schedule start`:
in order, stopping at the first one that fails, with the switch in `config/flags.json` asked first. A line never starts
`claude -p` itself. Before you use them:

- Cron runs in the machine's own time zone. The lines start with `CRON_TZ=`, which most cron versions
  honour. If yours does not, change the hours.
- Cron starts with a short PATH. Write the full path of `python3`, and put the folder of `claude` on cron's PATH: the runner looks
  for it there. With `"agent_runtime": "sdk"` the agent step calls `python3 -m premarket.launch.agent_sdk`, so `claude` is not needed,
  and `ANTHROPIC_API_KEY` must be in cron's own environment.
- Add an alert to a person when a line fails. In production nobody is watching a terminal.
- Keep the decisions with people. The scheduler's lines never approve, confirm or send.
