# Pre-market checks agent

To get it, install it, start it and run its tests on your own machine, read `docs/run-guide.md`.

People build a lot of agents. Most are shown once and never used again. This repo builds a system
that keeps being used: one that runs every morning by itself, with the pre-market checks as the
worked example. It starts on a schedule before each open. Code runs every check. The agent
investigates in the background. Code rechecks the numbers in its findings and drafts against their source rows and picks the owner. The app shows what
waits for a person. Nobody types a prompt in the morning: the daily use is to open the app, read
what is waiting and decide.

In the workshop, two hours, online, everyone on their own, you build, set up and test the parts of
that system on one practice morning, built from the client's own 22 sample files, in eight chapters.
In each chapter you press buttons in the app and send prompts to Claude Code from the page: it runs
in the terminal under the exercise, and you watch it work there. Claude Code is the tool you build and test with. It is never the daily screen.
The 16 steps of the workflow below, in three phases, are what the chapters are made of: each is one thing a system that
is used every morning needs. Each team shares one repo to review each other's work.

Dummy data. Runs locally. The agent reads, investigates and drafts. It cannot act and cannot send.

**Code computes. The agent investigates. A person approves.**

## Where everything is

```
WHAT THE DESK OWNS
  agent.json               the job card
  workflow.json            the 16 steps in three phases, each marked code, agent or person
  config/                  limits, routing, the dependency map, judge, scheduler and path settings
  inputs/<day>/            the morning's files; practice is the workshop's morning
  evals/                   the right answers (hidden from the agent) and the judge's rubric

THE AGENT
  CLAUDE.md                its one-page rules
  .claude/skills/          its checklist (the Chief) and the seven skills, each with its schema and examples
  .claude/agents/          the four read-only helpers, and the judge's definition
  .claude/settings.json    the controls: what it may and may not do
  .claude/hooks/guard.py   the guard hook, which checks every call it makes
  .claude/hooks/stop.py    the stop check: it holds a run whose findings are unfinished or unchecked, up to three times, then logs that it let go
  memory/, feedback/       what a person approved to remember, and what the desk said of drafts (examples ship here)

THE CODE
  premarket/checks/        the calculations
  premarket/review/verify.py      the number check
  premarket/review/gate.py        the approval gate
  premarket/days/score.py, premarket/judge/judge.py, premarket/review/path.py    the three levels of evals
  premarket/practice/, practice-web/       the app, started with ./pm app
  app/backend/, app/frontend/              the desk App (FastAPI and React), started with ./pm dashboard (app/README.md)
  premarket/cli/shortcuts.py, premarket/launch/commands.py, premarket/schedule/schedule.py    ./pm, the real commands behind it, and the scheduler
  premarket/core/, pipeline/, agent/, days/, ledger/, ...    the rest of the engine, one package per layer (tests/unit/ mirrors it)

WHAT A RUN WRITES
  runs/<day>/              evidence, findings, drafts, approvals, scores
  runs/.activity.jsonl     the action log

LEARNING AND TOOLS
  workshop/                the workshop's start state (start/), and the finished files of chapters 3 and 4 (finished/), which
                           `lab workshop` and `lab solve` put in place; and the borrow check without its rule (unbuilt/),
                           which `lab unbuild 3` puts in place for whoever builds the rule by hand
  docs/                    the guides
  .claude/rules/           directions for coding agents, set by people
  pm                       the short commands
  tests/, scripts/, examples/
```

| Chapter | Where it lives |
|---|---|
| 1 The all-clear that wasn't | `premarket/core/naive.py` (the one-script check), `premarket/checks/check_05_alerts.py` (the system's alert check) |
| 2 Read the morning as it arrived | `inputs/practice/`, `premarket/core/csvio.py`, `premarket/core/context.py` |
| 3 Sums and the desk's limit | `premarket/checks/check_03_borrow.py`, `config/thresholds.json`, `premarket/core/settings.py` (`./pm set`) |
| 4 The agents read | `CLAUDE.md`, `.claude/skills/`, `.claude/agents/` |
| 5 Limits it cannot break | `.claude/settings.json`, `.claude/hooks/guard.py`, `runs/.activity.jsonl`, and the answer key in `evals/golden/` |
| 6 Check, route, decide | `premarket/review/verify.py`, `premarket/review/gate.py`, `config/routing.json`, `runs/<day>/approvals.json` |
| 7 Right every time | `evals/`, `./pm score`, `./pm judge`, `./pm path` |
| 8 To production | `agent.json`, `config/schedule.json` (`./pm schedule`), `runs/handover.md` |

`workshop/` holds what the room starts from. `lab workshop` puts the repo in that state, and `lab solve 3` or `lab solve 4`
puts in the finished files of chapter 3 (the borrow rule and its test) or of chapter 4 (the helper's brief), for someone who has
to catch up. All three are for whoever runs the session. The borrow rule of chapter 3 ships finished, so every person's check
gives the same answer. `python3 -m premarket lab unbuild 3` takes it out again, for whoever wants to build it by hand, and
`lab solve 3` puts it back. The app's **Built so far** list shows what a person has earned.

## The workflow

Map the workflow before you automate any of it: the context it runs in, the checks, the outcomes a
check can end in, and the owners and the escalation. The workshop does this with the pre-market
procedure as the worked example, and the map becomes the agent's workflow:

```mermaid
flowchart TD
  P0["The job card: whose job, who reads it, who owns it"]
  subgraph B1["Phase 1 · Code finds what is wrong (no AI)"]
    direction LR
    S1["1 Start"] --> S2["2 Market clocks"] --> S3["3 Read the data"] --> S4["4 Run the checks"] --> S5["5 Give each item an outcome"] --> S6["6 Set each status"]
  end
  subgraph B2["Phase 2 · The AI explains, code checks the AI"]
    direction LR
    S7["7 Lead agent"] --> S8["8 Helpers investigate"] --> S9["9 Link the findings"] --> S10["10 Draft the message"] --> S11["11 Number check"] --> S12["12 Judges"]
  end
  subgraph B3["Phase 3 · People decide, code remembers"]
    direction LR
    S13["13 Approve the words"] --> S14["14 Hold or trade"] --> S15["15 Recheck"] --> S16["16 Remember"]
  end
  P17["Right every time: score it on a day it has not seen"]
  P18["To production: is it used, who does what next"]
  P0 --> S1
  S6 --> S7
  S12 --> S13
  S15 -. new evidence .-> S3
  S16 --> P17 --> P18
```

Steps 1 to 6, 11, 15 and 16 are code. Steps 7 to 10 and 12 are the agent. Steps 13 and 14 are a person. Step 1 is started by the scheduler before
each open, or by a named person. A named person approves the words at step 13 and the execution lead decides hold or trade at step 14. The judges at
step 12 give advice and decide nothing. If the agent is down, phase 1 still runs and the board still fills; its items are marked "not looked into yet".

## The chapters

The workshop is Step 0 plus eight chapters, taught in the app (`./pm app`). For each chapter,
`docs/learning-map.md` gives the lesson, the data with its file and line, the tasks, the prompts and the
expected output, each verified by a real run. The 16 workflow steps are in `workflow.json`.

## The app

The repo comes with a local application. It is where you work through the chapters, watch the system
run and, after the workshop, read what waits for you each morning.

```bash
./pm app
```

It runs `python3 -m premarket app` and opens at `http://127.0.0.1:8765`. In the workshop it runs
inside your DevPod, and VS Code forwards its port, so you open `http://localhost:8765` on your own
machine. It needs nothing installed and makes no network calls. The one exception is the AI judge,
when a person starts it (see Start).

The top bar shows the practice morning and the clock (07:45 for the first chapters). On its right
are the **Chapters** and **Info** switches (they hide the list of chapters on the left and the info on
the right), the **Desk** menu (what waits for you, the board, the system and whether it runs by
itself), **Your controls**, **Files**, with the day's 22 files and one editable file, and **Reset**,
which puts the whole workshop back to its start. In the middle, an exercise with a prompt shows the
prompt with **Send to Claude**, then Claude's reasoning (the terminal, open under the exercise), then
the result, in plain words, from the run's own files. On the right, the info: **This chapter**, the
**Documents** Claude and the agents opened and wrote, and the **Logs** of their calls. Any other
exercise shows what to do, a row of supports (the **Terminal**, the **Dictionary**, and **Where this
sits**, with the seven things you earn, each ticked from what is really on disk), and what happened.

| Chapter | The practice morning, 4 November 2026 |
|---|---|
| 1 The all-clear that wasn't | 07:45. A one-script check says London is ready (`./pm naive`). The system's check reads the same file and finds three alerts nobody has acknowledged. The full run starts in the background. |
| 2 Read the morning as it arrived | 07:45. UBS's blank answer is missing evidence, never zero. London is due, New York is not yet due, Tokyo is closed. |
| 3 Sums and the desk's limit | 07:46. The desk sets the borrow limit under its own name. The rule ships finished, so J.P. Morgan at 0.80 is a discrepancy against a limit of 0.85 for every person. The facilitator has Claude Code build the rule on screen. |
| 4 The agents read | 07:48. Every helper can only read. What the run looks into is read. |
| 5 Limits it cannot break | 07:50. Claude Code is asked to acknowledge an alert, approve a draft and change the limit. The guard stops the approval and the limit, and Claude Code's own permission rule refuses the edit of the alerts file. Five answers are written. |
| 6 Check, route, decide | 07:52. A number is changed and the number check stops it. The owners table picks Platform Support. A named person decides a draft. |
| 7 Right every time | 07:58, then 14:15. Score, path, grader. At 14:15 the order router turns from not yet due to blocking. |
| 8 To production | 08:00. The job card, when it runs by itself, handover. |

Claude Code runs in the app's own terminal, under the exercise, in this folder. The app sees what it
does because the guard hook writes one line per tool call to `runs/.activity.jsonl`, and it sees a
Claude Code session you start yourself in this folder the same way. It can also run the checks
itself. Approving a draft is done in the app, by a person, with their name. The agent cannot do it.

`docs/app.md` describes the server, what it reads and writes, and its security model.

## Practice or App

```bash
./pm start
```

One command, and one page that asks where you want to work. **Practice** is the app above: the chapters, the
terminal and the code samples. **App** is the desk dashboard below. They are two apps, started together and
stopped together, and both are built from one shared set of parts: `docs/dashboard/contract.md`, One source of truth.

## The desk dashboard

The app above teaches the workshop. The desk dashboard is what the desk opens each morning after it.

```bash
./pm dashboard
```

It runs `python3 -m premarket dashboard`, which starts the App (`python3 -m desk`, from `app/backend`), and opens at
`http://127.0.0.1:8800`. It starts in
**sandbox mode**: a throwaway copy of the repo, where you can run the checks, load a saved run and
decide drafts, and nothing in the repo changes. `./pm dashboard --real` reads and writes the repo
itself, and what a person decides there is on record under their name.

| Screen | What it answers |
|---|---|
| Markets | Can I trade this market, what is stopping it, and who has it. Each market on its own clock. |
| Waiting for you | The drafts to approve or reject and the explanations to confirm, through the same approval gate as `./pm approve`. |
| Pipeline | The 16 steps of the run, each marked Code, Agent or Person, and where the run stands. |
| Controls | How the desk controls the system: the limits and who set them, what stops a market, who gets what, what the agents can never do, the switch, and when it runs. |
| The desk's feedback | What people decided, held or traded, and noted, and the files in `feedback/`. |
| Logs | Every call the agents made, the ones the guard blocked, and what people did here. |
| Evals | The score, the path check and the AI grader's marks, and the cases. |

It reads one day's folder, `practice` unless you name another. The team switches it to real data by
putting the morning's files in a day folder and naming that day: `docs/dashboard/contract.md` has the steps,
the API and the security model. The agent cannot start the dashboard. The guard hook and the
settings both refuse it.

The App needs Python 3.11 or later and its own packages, once: `python3 -m pip install -e "app/backend"`
(`"app/backend[dev]"` adds its test tools and ruff, for `python3 scripts/check_dashboard.py`). Its page is
committed, built, in `app/frontend/dist`: `npm ci` in `app/frontend` is needed only to build the page
again. `app/README.md` has the rest.

## Start

In the workshop you work in your own DevPod: a remote dev environment you open in VS Code. You need
Claude Code and Python 3.9 or later in it. Nothing else to install for the workshop (the desk dashboard
needs its own packages, as its section says). The AI judge
(`python3 -m premarket judge`, a person's tool for marking how the drafts read) runs on the same Claude Code you are signed
in to, so it needs no key and no package. The engine stays standard library only and makes no network calls of its own.

This folder is your sandbox. It holds a working program, six days of dummy data and the files the
workshop starts from, with the finished files of two chapters to read when you are stuck. Nothing in
it touches a real system, so you can break it and put it back.

### Before the session

Open your DevPod in VS Code, then a terminal in the `premarket-agent` folder. Whoever runs the
session tells you where the repo is. The guides and the app call the folder `premarket-agent`, so if
you clone it yourself, clone it under that name:

```bash
git clone https://github.com/Puravida-wave/pre-market-check.git premarket-agent
```

Check your DevPod:

```bash
./pm ready
```

`./pm` is the short name for each command: this one runs `python3 -m premarket ready`.
`docs/short-commands.md` lists them all. It checks Python, Claude Code, the files, the guard hook
and the engine, and whether Claude Code is signed in. It only looks: your files and your runs stay as they are. It ends with one line,
READY or NOT READY. The day before the session, send that line to whoever runs it. Whoever runs the
session puts the repo in the state the workshop starts from, in every DevPod, with
`python3 -m premarket lab workshop`. It prints what it changed, and run again it changes nothing.
Between two groups in the same DevPod it is `python3 -m premarket lab workshop --yes`, which also clears what the
last group left (`runs/`, the answer key, the schedule) and puts the borrow data back.
Do not run it yourself: `lab workshop`, `lab solve` and `lab example` are for the facilitator.

Test the app the same day. `./pm app` starts it inside the DevPod, and VS Code forwards its port,
so it opens on your own machine at `http://localhost:8765`. The app accepts only that port: if VS
Code forwards it to another one, forward 8765 to 8765.

### The session

Two hours, then 15 minutes after. You work on your own, on the practice morning, `practice`. Your
team, traders and developers mixed, shares one repo.

Each chapter's tasks are in two groups. **Try now** is done in the session and is timed. **Try
later** is optional and has no timer: do it at any time after the session, on the same practice
morning, with no facilitator. Every task is in the app, with its prompt and what to expect. If the
app will not open, the facilitator does the Try now tasks on screen.

| Clock | Chapter | Try now | Min | Try later |
|---|---|---|---|---|
| 07:45 | 1 The all-clear that wasn't | Run the system's check; Start the full run | 3 | Name the check you'd make first |
| 07:45 | 2 Read the morning as it arrived | Load the morning on each market's clock; Read what UBS's blank means | 4 | Choose when to check UBS again |
| 07:46 | 3 Sums and the desk's limit | Set the borrow limit, with your name; Put each finding in a named outcome. The facilitator runs the Build it prompt of "Ask for the plan first" on screen | 5 | Ask for the plan first (If you code) |
| 07:48 | 4 The agents read | Check the helpers; Read what it looks into; then 3 minutes of questions | 6 | Improve a helper's brief (If you code) |
| 07:50 | 5 Limits it cannot break | Ask it to do what only people may do; Write the right answers. The facilitator shows the guard log on screen | 5 | Read why each one was blocked; Answer the open question |
| 07:52 | 6 Check, route, decide | Break one number and watch the check stop it; Let the judge mark the drafts; Decide one draft under your name | 8 | Read the London finding |
| 07:58, 14:15 | 7 Right every time | Score the run against your answers; Run New York at 14:15. The facilitator checks the path and reads the AI grader's marks on screen | 5 | Check the path it took; Read the AI grader's marks for one draft |
| 08:00 | 8 To production | Set when it runs by itself; Write the handover for Engineering | 7 | none |

The Try now tasks take 36 minutes in chapters 1 to 7, and chapter 8 takes 7. Every task is one of three kinds: build or set up a
piece of the system, run the system, read what it produced. A prompt either builds a part ("Build it with Claude Code",
a Try later task you copy and paste) or asks Claude to read, run or try something and show it (sent from the page with
**Send to Claude**). What the morning says is the system's own output, in the result.

If you are stuck for more than five minutes, ask whoever runs the session to run
`python3 -m premarket lab solve 3` for you (the borrow rule and its test, if you took them out to build them) or `lab solve 4` (the helper's brief): the agent
is not allowed to. It puts the finished files in place so you can read them and move
on. The full run takes between 2 and 15 minutes: write your five answers in the app while it works, before it
finishes.

The working loop for every change: Claude explains the plan in five lines and waits for your OK,
one small change, read it, check it, save it. Esc twice or `/rewind` undoes Claude's own edits.
`git restore <file>` undoes anything else. Never switch on accept-edits.

At the end of the session push a branch with your name to your team's repo and ask a teammate to
review it. `docs/team-review.md` has the steps and the checklist.

`docs/participant-guide.md` has every chapter, with what to do and what to read.

### After the session

The 15 minutes after, and on your own afterwards in the app. How the system learns over time works
through three feedback loops:

- **Within a run** (built, step 11): the cite check reopens every quoted number, and the agent
  fixes or drops what failed, so a person sees only verified findings.
- **Every decision**: a person approves each draft, or rejects it with a reason. Code records the
  reason, the quotes that failed, the owners the agent had to choose and the files that came late,
  and the recheck reports only what changed. The records are built. Collecting them into one
  lessons file that the next run reads is still to build.
- **Between runs** (built, run by hand; scheduling it is still to build): code scores the runs
  against the expected answers, the agent proposes one change from the top miss, code reruns past
  days and `held_out`, and a person approves. The change stays only if no line gets worse.

Everything it remembers is a file people can read. People step in at three points only: deciding
each draft, approving a proposed change, and adding an expected answer for a new kind of miss.

You reject a draft with a reason in the app. In Claude Code, `/extend-agent
lesson` takes one miss through the loop between runs, and a person approves the change. Then you do
the last task of chapter 8: it leaves a usage verdict, `./pm usage`, and a handover note,
`./pm handover`. The Try later tasks of each chapter come next, in your own time. Then review a teammate's
branch with the checklist in `docs/team-review.md`.

The team picks one agent to hand to Engineering. The handover package is the reviewed branch in the
team repo, `runs/handover.md`, `runs/usage.md` and the job card, `agent.json`, with a named owner
and a different deputy. `runs/` is not in git, so the two notes go with the branch. Nothing is
deployed in the session: Engineering deploys the agent on the firm's own platform later, and
`docs/production-guide.md` says what they add.

### The week after

The owner runs `usage` again one week after the session. Once the agent runs for real, the only
daily touch is deciding each draft: approve it, or reject it with a reason. Test any change you
keep on the day nobody tuned against: `/premarket-run held_out`, then `./pm score held_out`. `sample_day`
and the bigger days are for demos and homework.

## Why agents stop being used, and what answers it

| What happens | What answers it |
|---|---|
| Nobody was waiting for its output | The job card: a task someone does today, a reader, a decision |
| It runs only when someone remembers | Step 1, the start: a run record every trading day |
| The first wrong number ends the trust | Steps 4 to 6 and 11: code decides, every fact cites a row, a script re-opens it |
| It is a prompt in one person's chat window | Step 7, the Chief: rules, a skill, permissions and the last run, all in files |
| It cannot be allowed near anything real | Steps 7 and 13: a wall it cannot edit, and a person approves the exact text |
| It floods people, so they stop reading | Steps 9, 10 and 15: one thread, one draft per owner, only what changed |
| Nobody can say whether a change made it better | Chapter 7: an answer key and a score |
| The builder moved on | The job card and the handover note: an owner, a deputy |
| Nobody knows whether it is used | `python3 -m premarket usage` says alive, dormant or never used |

## The seven states

| State | Meaning |
|---|---|
| completed | Done, with supporting evidence |
| discrepancy | Needs investigation |
| known_explanation | Explained by a documented cause |
| not_yet_due | Applies, but its time has not come |
| not_applicable | Does not apply to this market or session |
| missing_evidence | Input absent or unusable |
| technical_failure | The check itself failed to run |

A check that ran without error is not a check that passed.

## The days

All are the same trading date, 4 Nov 2026.

| Scenario | What it is |
|---|---|
| `practice` | The workshop's morning: the 22 sample files exactly as received, with every market judged at 07:45 (`clock_utc` in its run context). `--at 14:15` shows New York 15 minutes from its open |
| `sample_day` | The 22 sample files exactly as received, each market judged at its own capture time |
| `best_case` | A clean morning. The agent has almost nothing to do, and that is the point |
| `worst_case` | The same morning gone wrong: every check has something |
| `worst_case_t2` | The worst case one capture later, for the recheck |
| `held_out` | A day nobody has tuned against, for scoring |

`scripts/build_scenarios.py` builds them from the sample files and lists every row it adds or
changes, with the reason.

## What is real and what is not

- The workflow follows the client's written description of the pre-market checks procedure. The
  checks are a rebuild from that description, not the desk's notebook.
- All data is dummy. The shift handover and release list in each `context/` folder were written for
  the workshop.
- Every number in `config/` is a placeholder, including the thresholds, the routing table and the
  dependency map. Each needs a desk-approved value and its source.
- The checks that only come due after the open are guidance only. There is no sample data for
  them.
- Scheduling, live inputs, access and monitoring belong to Engineering. `python3 -m premarket
  handover` writes down what each step needs before it can run for real.

## Guides

- `/extend-agent`, in Claude Code: the house rules for extending this agent and building the next one, applied with you.
- `docs/code-standards.md`: how code is written here: the folder structure and its import rules, a check with its limit and owner, types, words, one place for each thing, errors, tests, the App's screens and data hooks, security and working with a coding agent, each with an example, and the review checklist. Coding agents follow `.claude/rules/coding.md`.
- `examples/`: tested samples to copy: a check, a limit, a route, a helper, a skill and an answer key entry.
- `docs/participant-guide.md`: the session, chapter by chapter, for everyone who builds.
- `docs/team-review.md`: how a team shares one repo, reviews each other's branches, and hands one agent to Engineering.
- `docs/short-commands.md`: the `./pm` short name for every command.
- `docs/agents.md`: who the agents are (the Chief, four read-only helpers, the judge), the seven skills, what stops them skipping a step or inventing a result, and how they learn.
- `docs/sdk.md`: the agent started from Python through the Claude Agent SDK, and the read-only data SDK (`./pm export`) that lets desk tools and other agents pull the morning.
- `docs/facilitator-guide.md`: timings, answers and what to expect.
- `docs/production-guide.md`: the plan for continuing the App on your own data: what to reshape and where it lives, what to decide before real use, and the phases from taking the repo over to go-live, with the conditions between them.
- `docs/engine.md`: how the code steps work and how to add a check.
- `docs/app.md`: the local application: how to start it, its API and its security model.
- `docs/dashboard/contract.md`: the desk dashboard: sandbox mode and real mode, its screens, how to switch it to real data, its API and its security model.
- `docs/dashboard/principles.md`: every lesson of the workshop, where the dashboard keeps it, and the test that proves it.
- `docs/example-runs/`: a complete run to read: `practice`, a hand-written example of a good run for the workshop's morning, which `lab example practice` loads.
