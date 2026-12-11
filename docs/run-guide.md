# How to run it

These are the notes for running the pre-market check system on your own machine. They cover how to get it, install it, check it,
start it, work through a morning in the App and run the tests, and what to do when something goes wrong.

Type every command in a terminal, from the top folder of the repo (`premarket-agent`), unless the line says otherwise. On Windows,
type `pm` in place of `./pm`.

The repo ships with dummy sample data only. Nothing here needs your desk's data.

## 1. What you need

| What | Version | Where that version comes from |
|---|---|---|
| Python | 3.11 or later, for the App. The engine on its own runs on 3.9 or later. | `requires-python` in `app/backend/pyproject.toml` (`>=3.11`) and in `pyproject.toml` (`>=3.9`) |
| Node.js, with npm | 22, at 22.13 or later. No Node version is pinned: neither `app/frontend/package.json` nor `practice-web/package.json` has an `engines` field. | CI and the dev container use Node 22 (`.github/workflows/ci.yml`, `.devcontainer/devcontainer.json`), and so does phase 0 of `docs/production-guide.md`. The locked test tools (vitest 5.1, jsdom 29.1, in both `package-lock.json` files) ask for 22.13 or later on that line. |
| Claude Code | 2.1.284 or later, signed in. You need it only for what uses Claude: the agents and the AI grader. The checks, the App and the tests run without it. | `docs/short-commands.md` (`./pm ready`) |
| git | Any version that can clone the repo. | |

## 2. Get it

```
git clone https://github.com/Puravida-wave/pre-market-check.git premarket-agent
cd premarket-agent
```

- The first line copies the repo into a folder named `premarket-agent`. Keep that name: the guides and the App call the folder that.
- The second line moves you into it. Every command below starts from there.

## 3. What is in the folder

To use the App you only work with three of these: `app/`, `config/` and `inputs/`. The rest is the engine, the agents' rules,
the tests and the workshop. `README.md` has the full map, file by file, under "Where everything is".

| Folder | What it holds | Who changes it |
|---|---|---|
| `app/` | The desk App. `app/backend/` is its server, `app/frontend/` is the page you use, and `app/contract/` holds recorded server answers that the page's tests replay, so the two stay in step. | Developers |
| `premarket/` | The engine. It reads a morning's files, runs every check and gives each row one of the seven states. | Developers |
| `config/` | The desk's settings: the limits, who owns each kind of problem (the routing table), the dependency map and the scheduler. Every number here is a placeholder until the desk approves it. | A named person. Limits change only through `./pm set` or the Set button under Settings. |
| `inputs/<day>/` | One folder for each morning: the 22 files the checks read. The days that ship are dummy sample data. | You, when you add a day |
| `runs/<day>/` | Everything a run writes: evidence, findings, drafts, decisions and scores. It is not in the download: the first run makes it. | The engine and the App, never by hand |
| `history/` | The history database: who decided what, when, and on which file and line. It only takes new rows. It is not in the download: the first run makes it. | The engine, never by hand |
| `memory/` | Open issues a person approved for the agents to carry to the next run. | A named person |
| `feedback/` | What the desk said about past drafts. The agents cannot read it. | The App, when you decide a draft |
| `evals/` | The right answers the agents are scored against. Hidden from them. | A named person |
| `CLAUDE.md`, `.claude/` | The agents' rules, skills and helpers, and the guard that checks every call they make. | A named person, never an agent |
| `docs/` | The guides, this one included. | Anyone |
| `tests/`, `scripts/`, `examples/` | The engine's tests, the checks a build runs, and samples to copy when you add code. The App's own tests are in `app/backend/tests/` and next to each file of `app/frontend/src/`. | Developers |
| `practice-web/`, `workshop/` | Practice, the workshop's own app, and the files the workshop starts from. Not needed for the desk. | Whoever runs a workshop |
| `pm`, `pm.cmd` | The short commands: `./pm ready`, `./pm start` and the rest. `./pm` alone lists them. | Developers |

## 4. Install

Run these once:

```
python3 -m pip install -e "app/backend[dev]"
cd app/frontend && env -u NODE_ENV npm install
```

- The first line installs the App's server for this Python, with its test tools (pytest and ruff).
- The second installs the packages that build and test the App's page. Then go back to the top folder (`cd ../..`).

**Why `env -u NODE_ENV`.** Some shells set `NODE_ENV=production`. With that set, a plain `npm install` leaves out the build tools
and the test tools. `env -u NODE_ENV` clears it for that one command.

**On Windows,** `env -u` is not there. Clear `NODE_ENV` for that one command instead, then run `npm install` in `app/frontend`.

**Practice's packages.** You need these only to run Practice's tests (section 8). Practice's page is already built in the repo.
Run `npm install` in `practice-web`, with `env -u NODE_ENV` in front if your shell sets production.

The App's page is also built in the repo, in `app/frontend/dist`. `./pm start` builds it again when its code is newer. If Node.js
is not installed, it starts with the page as it was last built.

## 5. Check

```
./pm ready
```

This checks Python, Claude Code (its version and whether it is signed in), the model the job card pins, the guard hook and the
files, and it runs the practice morning's checks once. It changes nothing: your files and your runs stay as they are.

Each line starts with `ok`, `note` or `FIX`. The last line says READY, or NOT READY with what to fix. A laptop that passed ends like
this:

```
READY | Python 3.11.8 | Claude Code found | Claude Code 2.1.333 | Claude Code signed in | model claude-opus-5-5
```

- Fix each line marked `FIX`, then run it again.
- A `note` about the Agent SDK is fine. `./pm agent` and the App start the agents through Claude Code and do not need it.
- `./pm ready` does not check the App's packages or Node.js. `./pm start` and `./pm dev` check them as they start, and print the
  command for anything that is missing.

`./pm` on its own lists every short command. Each one prints the real command before it runs it.

## 6. Start

```
./pm start
```

This starts two apps and opens a page in your browser that asks where you want to work.

| App | Address | What it is |
|---|---|---|
| Practice | http://127.0.0.1:8765 | The training app from the workshop. |
| The desk App | http://127.0.0.1:8800 | What the desk opens each morning. |

- **Sandbox mode.** The App starts on a throwaway copy of the data. Nothing you press changes the repo. The bar shows the mode as a
  badge: Sandbox.
- **A taken port.** If a port is taken, it moves to the next free one (the App up to 8820, Practice up to 8785) and prints the
  address it used.
- **The page.** If the App's page is missing or older than its code, it is built first, and the build command is printed.
- **Stop.** Ctrl+C stops both apps, and the sandbox copy is removed.

```
./pm start --real
```

This opens the App on the repo's own record. What a person decides there is recorded under their name. Stay in sandbox until you
have taken the decisions in part B of `docs/production-guide.md`.

**For developers:**

```
./pm dev
```

This starts the App's server on 127.0.0.1:8810, and it restarts when a Python file changes. It also starts the page's dev server on
http://127.0.0.1:5180. Open the page. Here a taken port is refused, not moved. It runs on macOS and Linux only. Ctrl+C stops both.

## 7. A morning in the App

**First, say who you are.** Press **Say who you are** in the top bar. Type **Your name**, pick **Your role**, then press **Save who I
am**. Your role decides what you may do (`config/desk.json`):

| Role | May |
|---|---|
| AOMC analyst | Approve or reject drafts |
| Execution trader | Hold or trade a market |
| Engineer | Neither |

The page keeps nothing in the browser, so it asks again after a reload.

The desk has three tabs: **Today**, **To decide** and **Record**. On Today, the **Your morning** card lists the steps, marks the one
you are at, and gives you the one thing to press.

1. **Run the checks.** The button sits on Today, beside the line that says how fresh the data is. This is code only, with no
   Claude, so it costs nothing. Each market gets a status, what stops it, its owner and its next step.
2. **Run the agents.** The button is on the Your morning card. This step uses Claude. The agents look into what the checks
   flagged and draft one message per owner. They change no state and send nothing. Before a run starts, the dialog shows the limits
   from the job card, `agent.json`:

   ```
   "run": {"model": "claude-opus-5-5", "max_turns": 100, "max_minutes": 30, "max_budget_usd": 10}
   ```

   That means the model, at most 100 turns, 30 minutes and $10 a run. A run that hits a limit stops and says which limit. The cost
   shown is Claude Code's estimate, not a bill. A run takes between 2 and 15 minutes, and you can stop it.
3. **To decide.** Read each draft in full. Then do one of three things:
   - **Approve** it as it is.
   - **Edit** it, then approve your version. Your version gets the same checks as the agent's draft, and the agent's draft is kept
     as it was.
   - **Reject with a reason.**

   Nothing is ever sent. A person sends the message with the desk's own tools. The same tab lists each explanation the agents gave
   for a problem. A person confirms those before any draft can be approved. When a draft cannot be approved yet, its card says why.
4. **Hold or trade** each market that is due, on Today. Press the market's row. Its panel has **Hold** and **Trade**. Then confirm
   under your name. This is a record of your decision, not an order.
5. **Notes.** Press **Add a note** on a market, a finding or a draft.
6. **Record.** This is the audit trail, newest first. It holds every decision on a draft, every answer to an explanation, every
   hold or trade and every note. Each has the name, role, time and exact words. An edited draft shows your version beside the
   agent's. Notes are under **Feedback**.
7. **Logs.** The Logs panel on the right of Today shows each line as it happens: each agent's calls, what the guard allowed or
   blocked, and the steps. It starts open on a window 1280 px wide or more. On a narrower window, press the arrow at its top to
   show it. **Open the logs** goes to the full Logs tab.
8. **Engine room.** The **Engine room** button in the bar switches the tabs to Run, Logs, Sources, Evals and Settings. These show
   the agents and the scheduler, every log line, every file the run read, the scores, and the limits and people. They are for
   whoever runs the system. **Desk** switches back.

## 8. Run the tests

Run each line from the top folder. A line that starts with `cd` leaves you in that folder, so go back up before the next one. No
test starts Claude Code or spends anything.

```
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests
cd app/backend && PYTHONDONTWRITEBYTECODE=1 python3 -m pytest
cd app/frontend && npm test
cd practice-web && npm test
python3 scripts/check_dashboard.py
```

- **The engine.** This takes some minutes, because several tests start a server. On a laptop that is about 6 minutes.
  `PYTHONDONTWRITEBYTECODE=1` stops Python from writing `__pycache__` folders: a few tests check that the repo is left as it was
  found.
- **The App's server.** Most tests ask the App in-process and bind no port.
- **The App's page.** `npm test` sets `NODE_ENV=test` itself, because the tests need React's development build.
- **Practice's page.** Its tests run in test mode whatever `NODE_ENV` your shell sets.
- **Every gate of the App, in order.** This runs the App's server tests, its lint and its other gates in one go.

## 9. When something goes wrong

**A port is taken.** `./pm start` moves to the next free port and prints the address, for example
`Port 8800 is busy, so the dashboard is on ...`. If every port in the range is taken, it says `Ports 8800 to 8820 are all in use.`
Close the other program, or pick a port with `./pm start --port N`. If the program on the port is this App, already running, use
that one. `./pm dev` refuses a taken port: stop the other program first.

**The page says "This page could not go on".** Press **Load the page again**. This happens when the App was updated or restarted
while the page was open. Nothing you decided is lost, because the server keeps it. If the page still fails, look at the terminal
where you typed `./pm start`. If the App stopped, start it again.

**The agents will not start.** The App says why in one sentence. The usual reasons:

- Claude Code is not installed, is too old, or is not signed in. `./pm ready` says which and what to do.
- A run is already working on the day: the agents, a recheck or the checks. Wait for it to finish, or stop it.
- The run reached a limit on the job card, `agent.json`. It says which one, and the day's status says `over_budget`. Raising a
  limit is the owner's decision (part B5 of `docs/production-guide.md`).
- The checks have not run yet for the day. Run the checks first.
- The agent stage is switched off: `"agent_enabled": false` in `config/flags.json`. Only a person changes that file.

**A check or a decision is refused.** Every refusal is one sentence that says why. It ends by saying that nothing was recorded,
run or changed. The usual reasons:

- You have not said who you are: "Say who you are first: click your name in the top bar."
- Your role may not do it: "Only AOMC analyst may approve or reject a draft, and ..."
- Something else is working on the day: "Wait for it to finish before you ..."
- A draft cannot be approved yet. Two things must happen first: the number check must pass on the files as they are now, and a
  person must confirm every explanation. The draft's card says which is missing.

**Where the logs are.**

- **In the App.** The Logs panel on Today, and the Logs tab in the Engine room. A row opens in a panel on the right. The day's
  log can be exported for an audit.
- **On disk.** `runs/<day>/` holds what a run wrote: evidence, findings, drafts, approvals and scores. `runs/.activity.jsonl` has
  one line for each call an agent made. `runs/agent.log.jsonl` has one line for each run of the agents: the models, the
  versions, the estimated cost and the limits.
- **In sandbox mode** the run's files are in the throwaway copy, `$TMPDIR/premarket_dashboard_<random>/`, not in the repo's
  `runs/`. They are removed when the App stops. Export the log from the Logs tab first if you need it.

## 10. Before real use

- The sample data is dummy, and every number in `config/` is a placeholder until the desk approves it.
- Work through `docs/production-guide.md` first: part A makes it yours, part B is the decisions to take before real use (sign-in
  comes first: today the App has none), and part C is the plan in phases.
- Never put the desk's real files in a public repo. Keep your data inside your network.
