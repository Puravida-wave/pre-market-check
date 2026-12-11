# Production guide: continuing the App on your own data

For the desk's traders and engineers who take this repo over. This is the plan for continuing the App and reshaping it to your own markets,
data, procedure and people. Your data stays inside your network. Nothing in this plan needs you to send it to us.

Read it with `docs/code-standards.md` (how code is written here), `docs/agents.md` (the agents and the wall around them) and
`docs/dashboard/contract.md` (what each screen and endpoint does). The timings are a suggestion. The conditions between phases are not.

## What you are taking over

| Part | Where | What it does |
|---|---|---|
| The engine | `premarket/` | Python 3.9, standard library only. Reads the morning, runs every check, gives every row one of seven states, checks the agents' numbers and keeps the record. In subfolders: `core/`, `checks/`, `skills/`, `agent/`, `pipeline/`, `review/`, `days/`, `launch/`, `judge/`, `ledger/`, `schedule/`, `cli/`, `practice/`. |
| The agents | `CLAUDE.md`, `.claude/` | The Chief and four read-only helpers look into what the checks flag and draft one message per owner. The judge marks how a draft reads. The guard hook, the stop check and `.claude/settings.json` are the wall. |
| The App | `app/backend/` (FastAPI), `app/frontend/` (React) | What the desk opens each morning. `app/README.md` says how to run, test and extend it. |
| Practice | `premarket/practice/` (its server), `practice-web/` (its page), `workshop/` | The workshop's app. Not part of production. The App is built from its shared parts in `practice-web/src/shared/`, so keep that folder. |

The App is laid out for traders:

- **Today.** One sentence from the server that answers "Can I trade each market at its open?". A line that says how fresh the data is, with
  **Run the checks**. One table of markets in open-time order: status, what stops it, owner, next step. Then **Needs you**. The running
  log is docked beside it, live: each agent's calls by name, what the guard allowed or blocked, the steps and the processes' output.
- **To decide.** Every draft and explanation waiting for a person, in full, with Approve and Reject with a reason. Nothing is sent.
- **Record.** Every decision, newest first, with the name, role, time and exact words. The audit trail.
- **Engine room.** One button that opens Run, Logs, Sources, Evals and Settings: the agents, the scheduler, every log line, every
  source read, the scores, the limits and the harness.

## What stays the same

- Code decides every state, number and owner. The agents read and draft. A person decides.
- The seven states, the number check, the approval gate and the scoring.
- The wall: `CLAUDE.md`, the skills, the helpers, `.claude/settings.json` and the hooks in `.claude/hooks/`. Do not loosen any of them to
  make something run.
- The agent drafts and cannot send. A named person approves the exact text, a person decides hold or trade, and a person sends it with
  the desk's own tool.
- Nothing waits for the AI. The checks go out on their own.

## The path

```mermaid
flowchart LR
  P0["0. Take the repo over<br/>engineering"] -->|"every suite green on a laptop and in CI"| P1["1. Agree the rules<br/>owner and desk"]
  P1 -->|"no placeholder left, part B answered"| P2["2. Connect the data, sign in, deploy<br/>engineering and security"]
  P2 -->|"a full day loads, sign-in proved, restore tested"| P3["3. Run beside the manual checks<br/>engineering and desk"]
  P3 -->|"usage alive, three clean runs on unseen days"| P4["4. Prove it and hand over<br/>owner"]
  P4 -->|"go-live decision"| PROD["Production"]
```

## A. Make it yours

Six things are the desk's own. Each lives in config the desk owns and in one place in the code. Change the config first. Change code only
where the config cannot say it.

| What | Config (the desk owns) | Code (engineering owns) |
|---|---|---|
| Markets and sessions | `config/markets.json`, `config/blocking.json`, the day's `context/run_context.json` | the market table in `premarket/core/context.py`; the clock report in `premarket/core/clocks.py` |
| Data sources | `config/dictionary.json` | the read step in `premarket/pipeline/steps.py`, the reader in `premarket/core/csvio.py`, one adapter per source beside the reader |
| The procedure as checks | `config/thresholds.json`, `config/blocking.json`, `config/dependencies.json` | `premarket/checks/`, with the tests in `tests/unit/checks/` |
| The routing table | `config/routing.json`, `sop_routes` in `config/desk.json` | none: a check names a route, code looks up the owner |
| People and roles | `roles` in `config/desk.json`, your directory's groups | `app/backend/desk/services/who.py`, `app/backend/desk/core/checks.py` |
| Findings to skills | `.claude/skills/`, `.claude/agents/` | `premarket/skills/` (the library as the engine reads it) |

### A1. Your markets and sessions

- **Venues by MIC.** One line per market in `config/markets.json`: its time zone, by the name the time zone database uses, and its
  continuous hours in local time: `"XHKG": {"zone": "Asia/Hong_Kong", "open": "09:30", "close": "16:00"}`. The markets on Today, their
  names and their order are in `config/blocking.json`: `{"mic": "XNAS", "name": "New York", "also": ["XNYS"]}`. `also` puts two MICs on
  one line.
- **Calendars and open times.** Generate `trading_hours.csv` each morning from your exchange calendar service, never by hand. One row per
  market per trading date, with the columns `Env`, `Region`, `TradingDate`, `Name` (the MIC), `TradingHours.IsValidDay`,
  `TradingHours.ContinuousOpenTimeUtc` and `TradingHours.ContinuousCloseTimeUtc`. Every time is UTC and ends in `Z`.
- **Holidays and half days.** A holiday is a row with `IsValidDay` set to `False`: the market is shut and nothing is due. A half day is a
  row with the early close. Close prices are compared with the previous valid session, so a skipped holiday is a known explanation, not a
  break.
- **The day's context.** `context/run_context.json` names the trading date, the environment (`"environment": "PROD"`) and what applies
  today (`borrow_check_applies`, `orderbook_check_required_for`, `tto_regions`).
- **When connections are due.** `connectivity.expected_lead_minutes` in `config/thresholds.json` (60 today) says when a market's feeds and
  engines are judged. Before then they are not yet due, never failed.
- **Prove it.** `./pm clocks <day>` compares every session with the market's own clock, summer time included. It exits 0 only when every
  market matches and every time in the day's files says its zone. Run it on each generated calendar.
- **Code.** The market table and its phases are in `premarket/core/context.py`. The clock report is in `premarket/core/clocks.py`. The
  table fails closed: two rows for one market on one date stop it, and the checks that need markets report a technical failure.

### A2. Your data sources

Today the 22 sample files sit in `inputs/<day>/`, and step 3, Read the data, reads them as text. Replace them one source at a time.

- **One adapter per source, behind the same step.** An adapter reads one source and gives the read step the rows a CSV gives today: the
  columns `config/dictionary.json` names, every cell as text, and each row with its line or record number for the citation. The checks do
  not change. For example, the adapter for borrow gives the rows of `borrow_check.csv`, with `PrimeBrokerBankName`,
  `BorrowUtilisationStats.RequestedBorrowDollars` and `BorrowUtilisationStats.ApprovedBorrowDollars` as text, and an empty cell where a
  broker has not answered.
- **Where it plugs in.** A check reads only through `ctx.table(<file name>)`, which reads through `csvio.read_table`
  (`premarket/core/context.py` and `premarket/core/csvio.py`). The read step that keeps each receipt is `load` in
  `premarket/pipeline/steps.py`. Add one adapter module per source beside the reader, and a small registry keyed by the file name the
  checks ask for (the `FILES` line at the top of each check). A name with no adapter keeps the folder read, so you move one source at a
  time.
- **A snapshot time and a fingerprint, never a copy.** Read each source as of a time: an as-of query where the source keeps its own
  history, or the file the source dropped, read where it lies. The run keeps a receipt in `inputs` of `runs/<day>/run.json`: the source,
  its as-of time, its row count and the sha256 of what was read. Do not copy a source into the repo or into `runs/`. A recheck or an audit
  reads the same as-of time again and compares fingerprints. The Sources screen shows each read: how it is read, the time it is as of, its
  rows and its fingerprint.
- **Missing stays missing.** A source that has not answered by its time is missing evidence, never an empty table read as fine and never
  zero. Give each source a named owner and an expected arrival time. Today `premarket_sample_sources.csv` carries `captured_at_utc` for
  each market.
- **Access.** One read-only service account per source. Secrets in your vault, never in the repo and never in the agents' environment.
- **The context.** The day folder (`inputs/live/`) still holds `context/`: `run_context.json`, the shift handover and the release notes.
- **The App.** The App reads a run through one seam, `app/backend/desk/sources/`. You should not need to change it: the adapters sit in
  the engine, so `./pm`, the scheduler and the App all see the same reads.

### A3. Your procedure as checks

- **One check per file**, `premarket/checks/check_NN_<what>.py`, with its test in `tests/unit/checks/`, registered in
  `premarket/checks/__init__.py`. The top of the file names `CHECK_ID`, `NAME`, `SOP_STEP` (your procedure's step), `STREAM` (the helper
  that looks into what it flags) and `FILES`. Copy `examples/checks/check_17_alpha_strength_range.py`. The rules are in
  `docs/code-standards.md`, section 2.
- **Limits in config, with who set them.** Every number is in `config/thresholds.json`, with a `_source` that says who set it, when and
  why. A person sets one with `./pm set borrow.min_approval_ratio 0.85 --by "<name>" --why "desk limits review"`, or with Set on the
  Settings screen. Both write `Set by <name> at <UTC time>. Why: ...`. A limit nobody has set is `null`, and what only that limit can decide
  is missing evidence: "No limit set, no verdict." Every value marked placeholder today needs a desk-approved number before real use.
- **What stops a market.** In `config/blocking.json`, `blocks` lists the checks whose open items stop a market, and `exceptions` the ones
  the desk wants to see without stopping it: `"5": "an alert nobody has acknowledged"`.
- **What links to what.** `config/dependencies.json` says whose findings join, and `config/dictionary.json` says what each column is and
  which IDs join files. Replace the placeholder map with yours.
- **Fit it to your desk.** Take out the checks your desk does not run. Build the post-open checks once their data exists: today they are
  guidance only, because there was no sample data for them. After each change, update the expected states the tests hold and the engine's
  answer keys (`tests/make_golden.py`).

### A4. Your routing table

- **A lookup, not a judgement.** `config/routing.json` has one route per kind of escalation, each with an owner and a recheck time:
  `"feed_connectivity": {"owner": "Platform Support", "recheck_minutes": 15}`. A check names the route (`route="feed_connectivity"`) and
  code looks up the owner. A route the table does not have goes to `default`.
- **Owners are teams, not people.** A person goes on leave, moves desk or leaves. A team's queue stays. A draft is named for its owner
  exactly as the table writes it (`Platform Support.md`), and the number check fails any other name. Who is on call in a team belongs in
  your paging tool, not here.
- **Your procedure's owners.** `sop_routes` in `config/desk.json` lists the owner your procedure gives each kind of escalation.
- **Recheck times** are placeholders. The desk sets them: `./pm set recheck.borrow_broker_side 10 --by "<name>"`.

### A5. Your people and roles

- **Roles.** `config/desk.json` says what each role may decide: `"execution_trader": {"label": "Execution trader", "may":
  ["decide_hold_or_trade"]}`. Today an AOMC analyst approves drafts, an execution trader decides hold or trade, and an engineer does neither.
  Rename them to your roles. Keep the two permissions apart, so approving the words and deciding hold or trade stay two decisions.
- **People.** Today `config/people.json` holds the role each person saved for themselves. With sign-in (B1) the name and the role come
  from your directory, and that file and `PUT /api/desk` go.
- **The job card.** `agent.json` names the owner and a different deputy, the reader, `ready_by`, `if_late` and `delivered_to`. Fill every
  empty line.
- **Code.** Who is at the page: `app/backend/desk/services/who.py` and `app/backend/desk/api/people.py`. The role check before a decision:
  `check_may` in `premarket/core/people.py`.

### A6. Your kinds of findings, mapped to skills

- **One skill per kind of finding**, `.claude/skills/<name>/`: `SKILL.md` (the steps), `schema.json` (the shape of the answer, with
  `x-checks`, the checks it handles, and `x-required-reads`, the files a finding must rest on) and `examples/` (two or three cases from your
  own mornings, file and line kept). Every check belongs to exactly one skill: a test fails when a new check has none.
- **Rebuild the examples.** The seven skills (alerts-triage, position-break, borrow-followup, risk-instruction-trace, forecast-staleness,
  handover-reading, escalation-draft) are built from the sample morning. Rebuild their cases from your own mornings. Never invent one: where
  your data has no case, the skill has none.
- **Helpers stay read-only.** Each helper is `.claude/agents/<stream>.md` with `tools: Read, Grep, Glob` and nothing else, and reads only
  its own slice of the evidence. A check's `STREAM` names its helper. Regroup the four streams if your desk splits the work differently.
- **Changes go through the gate** (B7).

## B. Decide before real use

Eleven decisions. Each says why it matters and what we recommend. Write down each answer, who made it and when, next to the job card.

### B1. Sign-in and roles: the biggest gap

Today the App has no sign-in. Anyone who can reach the page can save any role for themselves and decide as that person. `./pm approve` on
the command line is not gated at all.

**Why it matters.** The record says who approved the words and who decided hold or trade. Without sign-in that name is typed, not proved.

**Recommended.**
- Put the App behind your single sign-on at the TLS proxy (OIDC or SAML). The proxy passes the signed-in identity to the App in a header
  that only it can set.
- Map roles from your directory: one group per role, for example `execution-traders` to `decide_hold_or_trade` and `aomc-analysts` to
  `approve_drafts`. Give the Engine room's actions (start the agents, the scheduler, the Terminal) to the engineer and owner roles only.
- Take the name and role from the sign-in on every change. Remove `PUT /api/desk` and the who-you-are form. Record the directory's stable
  id beside the name.
- Keep the per-launch token and the Origin and JSON checks. They stop another website. Sign-in stops another person.
- On the service host, decisions go through the App only. `./pm approve`, `./pm confirm` and `./pm set` stay for an engineer on a laptop
  and a sample day.
- Where: what a change needs is `app/backend/desk/core/checks.py`, who is at the page is `app/backend/desk/services/who.py`, and the role
  rules are `config/desk.json`.

### B2. Data stays inside

**Why it matters.** The desk's data, positions and counterparties never leave your network, and an agent sees only what it needs.

**Recommended.**
- Run the App, the engine and the agents on a host inside your network.
- Each helper reads only its own slice, `runs/<day>/evidence/<stream>.json`, which code writes before the agent starts. Keep it so.
- No internet in the agents' environment. Block egress at the network and allow only the route to Claude. The guard refuses web tools, but
  a network rule does not depend on the agent's settings.
- Reach Claude only through your approved route (your cloud provider's Claude service, which `CLAUDE_CODE_USE_BEDROCK` or
  `CLAUDE_CODE_USE_VERTEX` selects, or your firm's own agreement) and under the data terms your legal team agreed: retention, no training
  on your data, region.
- The history keeps fingerprints, never values, and the App's answers and logs leave this machine's paths out. Keep both when you add a
  source.

### B3. Read-only by design

**Why it matters.** Every guard in this repo assumes the App never acts. One write credential changes that.

**Recommended.** Keep the line. The App and the agents never acknowledge, resubscribe, fail over, unpause, change a live setting or send.
Hold or trade is a record, not an order. The host holds read-only accounts only. If the desk later wants a system that acts, build it
apart, with its own review, never as a new tool for the agent.

### B4. Sandbox versus real mode

Sandbox works on a throwaway copy, and nothing reaches the record. Real reads and writes the repo, and each decision is on the record
under a name.

**Why it matters.** A trader must never take a rehearsal for the record, or the record for a rehearsal.

**Recommended.** The production service runs `--real`, on the live day only. Sandbox is for training and for trying a change, on sample
days (`practice`, `worst_case`), on a laptop or a test host. Never run sandbox on live data: its copy lies in the temp folder and holds what
the agent may not read. Keep the badge, the title and the bar's colour different in the two modes, as they are.

### B5. Cost and limits per run, the schedule, and who watches spend

**Why it matters.** An agent with no limit runs on. A schedule nobody watches stops being used.

**Recommended.**
- Keep the `run` block of `agent.json`: `{"model": "claude-opus-5-5", "max_turns": 100, "max_minutes": 30, "max_budget_usd": 10}`. A run
  over a limit ends as over budget or a technical failure, and the checks' findings still go out. Measure your cost per run in phase 3 and
  set the budget from it.
- One job per open, about 60 minutes before it, in `config/schedule.json`: `{"name": "London", "at": "07:00", "steps": ["run", "agent",
  "cite"]}`, then a `recheck` job before the next open. `late_after_minutes` says when a job counts as late.
- The job card's owner reads the spend each week: `runs/agent.log.jsonl` has the cost of every run, and Settings shows what the runs cost.
  Set a monthly cap at your model provider too, so a fault cannot run up a bill.

### B6. Model pinning, and upgrades only through the eval gate

**Why it matters.** A short name such as `opus` moves to a newer model by itself. A run on another model is not the run you tested.

**Recommended.** Keep the full names: the Chief and the judge on `claude-opus-5-5`, the helpers on `claude-sonnet-5-5`. Pin the Claude Code
version on the host as well (2.1.284 or later; the runner refuses an older one). There is no fallback model. To upgrade, rerun the
regression days and `held_out` on the new model, pass `python3 scripts/ci_evals_gate.py`, and read every scorecard line by line. Keep the
upgrade only if no line got worse, and the owner signs it.

### B7. Answer keys written by people before a run; skills change only through the gate

**Why it matters.** A key written after the run measures nothing. A skill changed by hand drifts, and nobody can say whether it got
better.

**Recommended.** The desk writes the expected findings of a day in `evals/golden/<day>.agent.json` before anyone runs the agent on it. No
agent reads or writes that folder. Add one real morning a month, a quiet one too. A skill, its examples or a key changes only as a
proposal (`feedback/proposals/<date>-<skill>.md`), through the eval gate, accepted under a name with
`./pm skill accept <skill> --because <proposal> --by "<name>"`, which records the version. Never change a key to match what the agent
wrote.

### B8. Nothing waits for the AI

**Why it matters.** The desk needs the checks at every open, whether Claude answers or not.

**Recommended.** Keep the order: the checks run first and fill Today on their own, and the agents add their notes after. If Claude is
down, over budget or out of time, the items say "not looked into yet". `config/flags.json` turns the agent stage off in one line,
`"agent_enabled": false`, and it fails closed. Alert on any agent status other than `ran`. In phase 3, run one morning with the switch off
on purpose.

### B9. Deploying

**Why it matters.** Today the App listens on 127.0.0.1 on a laptop. A service for the desk needs TLS, sign-in, restarts, health checks and
backups.

**Recommended.**
- Build the page in CI: `npm ci`, `npm run typecheck`, `npm test` and `npm run build` in `app/frontend`. Ship `dist/` with the backend as
  one artifact. CI already checks that a committed bundle is the one its source builds.
- Run the backend as a service (systemd or a container): `python3 -m desk --real --day live --no-open --port 8800`, bound to 127.0.0.1,
  behind your TLS proxy. The App answers only a `Host` of `127.0.0.1:<port>` or `localhost:<port>`: have the proxy send that, or add the
  proxy's name to the Host check in `app/backend/desk/core/wall.py`.
- Never run Practice on the service host (`./pm start`, `./pm app`): its Terminal is a real shell.
- Health checks: `GET /api/version` needs no token, so use it for liveness. For readiness, run `./pm ready` and
  `./pm history verify` on a timer and alert when either fails.
- Backups: `runs/` (every run, decision and log) every night, and `history/history.db` as IT backs up any database. Copy each sealed file
  to write-once storage. Test a restore every quarter.
- Keep `runs/` and `history/` on the host's own disk, one service per repo. The day locks are the operating system's file locks, and a
  network share may not hold them.

### B10. Logs to your log platform

**Why it matters.** Audit and support look for every call, block and decision in the place they already search.

**Recommended.** Ship these files with your log forwarder. Each is JSON lines, and lines are only ever added:

| Log | File | What it holds |
|---|---|---|
| The guard log | `runs/.activity.jsonl` | every tool call an agent made, allowed or blocked, with the guard's reason |
| The agents' log | `runs/agent.log.jsonl` | one line per run: the models that served it, the Claude Code version, the cost, the limits, and a fingerprint of the settings, hooks, skills and helpers |
| The desk log | `runs/desk.log.jsonl` | every change a person made in the App, and every refusal |
| The scheduler's log | `runs/schedule.log.jsonl` | each job, its outcome and its times |

The live log on Today (`GET /api/live`) is drawn from these files and the output of the processes the App started: ship the files, not the
screen. Rotate the guard log only between runs, because the stop check reads it, and it stops growing at 20 MB. When the desk log is full
the App refuses every change until a person moves the file. Alert on a blocked call in a run nobody watches, an agent status other than
`ran`, a late job, a failed `history verify` and a desk log near its limit.

### B11. Who owns what

| What | Owner | How it changes |
|---|---|---|
| The checks' rules, the limits, the routing table, the blocking list, the roles, the answer keys, the job card | The desk: the job card's owner and deputy | `./pm set`, or a change the desk signs off |
| The engine, the App, the adapters, CI, the deployment, the backups | Engineering | A pull request, a code review, every suite green |
| The guard hook, the stop check, `.claude/settings.json`, the deny rules, the sign-in and role mapping, network egress | Security | A pull request with a failing test first, reviewed by security; the copies in `workshop/start/` kept in step |
| The model, its route, the data terms, the go-live | The owner, with model risk and legal | The eval gate, then your model risk review |

## C. The plan

### Phase 0. Take the repo over (engineering, about one week)

1. Put the repo in your own git host. CI runs every suite: the engine's tests on Python 3.9 and 3.11, Practice's page, every gate of the
   App (`python3 scripts/check_dashboard.py`), ruff and the evals gate (`.github/workflows/ci.yml`). Make its `ci` job the required check.
   On another CI system, run the same commands. No job holds a secret or calls a model.
2. Set up a developer laptop: Python 3.11, Node 22, Claude Code 2.1.284 or later. Then `python3 -m pip install -e "app/backend[dev]"`, and
   `npm ci` in `app/frontend` with `NODE_ENV` unset.
3. `./pm ready` says READY. `./pm start` opens the App in sandbox mode on 8800, with Practice on 8765. `./pm dev` runs the App for
   development: the backend on 8810 and the page's dev server on 5180.
4. Every suite is green on the laptop: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests`, `python3 scripts/check_dashboard.py`,
   `ruff check .`, and `npm run typecheck` and `npm test` in `app/frontend`.
5. Read `docs/code-standards.md`, `app/README.md`, `tests/README.md` and `.claude/hooks/README.md`.
6. Decide whether to keep Practice for training new people. Keep `practice-web/src/shared/` either way.

**Condition to move on:** a fresh clone runs every suite green on a developer's laptop and in CI.

### Phase 1. Agree the rules (owner and desk, about two weeks; it can start during phase 0)

1. In `agent.json`, fill every empty line: the task it replaces, the time it takes today and the target after go-live, when it runs and
   by when it must be ready (`ready_by`), what happens if it is late (`if_late`), the reader and where the result lands for them
   (`delivered_to`), the decision it feeds, an owner and a different deputy.
2. Your markets and sessions (A1): the markets on Today, their MICs, time zones and hours, confirmed by the desk.
3. Your limits (A3): every value in `config/thresholds.json` desk-approved, each with its `_source`.
4. Your routing table (A4): a team for every route, with recheck times, including brokers, market access, platform support and
   forecasting support.
5. Your roles (A5): the desk names the roles and the directory groups. Security creates the groups.
6. Your dependency map and blocking list (A3), and which skill and helper takes each kind of finding (A6).
7. In `evals/golden/`, the expected findings of at least three real past days, written before anyone runs the agent on them.
8. The eleven decisions of part B, each with an answer, a name and a date.

**Condition to move on:** `python3 -m premarket handover` lists no placeholder value and no unfilled line, and every decision of part B
has an answer and a name.

### Phase 2. Connect the data, sign in, deploy (engineering and security, about three weeks, in two tracks)

Track 1, the data (engineering):

1. One adapter per source (A2), one source at a time, each with a named owner and an expected arrival time. A snapshot time and a
   fingerprint, never a copy.
2. Generate `trading_hours.csv` each morning from your calendar service. `./pm clocks live` exits 0.
3. Write the day's `context/` folder: `run_context.json` (what applies today), the shift handover and the release notes.
4. Check each source on arrival: its columns match the dictionary, it came on time, it has rows. A source that has not answered stays
   missing, and the engine reports it as missing evidence, never as zero.
5. Add `live`, in backticks like the other names, to the list of days in four files: `CLAUDE.md`,
   `.claude/skills/premarket-run/SKILL.md`, and their copies that `lab workshop` puts back (`workshop/start/CLAUDE.md` and
   `workshop/start/.claude/skills/premarket-run/SKILL.md`). A person makes this change; the agent is not allowed to. Nothing else in the
   rules or the checklist changes. Then run the suite: one test checks that `CLAUDE.md` and the skill name every folder under `inputs/`,
   and another that the copies in `workshop/start/` are the files in use.
6. Read-only service accounts, secrets in your vault, and no internet in the agents' environment (B2).

Track 2, sign-in and deployment (engineering and security):

7. Single sign-on, and roles from your directory (B1). `PUT /api/desk` and the who-you-are form go.
8. The service host, the TLS proxy, the health checks and the backups (B9). Practice is not on that host.
9. The logs to your platform (B10). Claude through your approved route, with egress closed (B2).

**Condition to move on:** a complete day loads with `python3 -m premarket run live`, and every source is accounted for with its as-of time
and fingerprint. A person signs in, and their decision on a test morning carries their directory identity; a person without the role is
refused. A restore from backup has been tested.

### Phase 3. Run beside the manual checks (engineering and desk, about two weeks or more)

1. Schedule one run per market at the times the job card gives in `runs_when` (about 60 minutes before each open), and alert as `if_late`
   says when a result is not ready by `ready_by`:
   - `./pm morning live`: the checks, then the agent, then the number check, in order, stopping at the first one that fails;
   - or `python3 -m premarket schedule cron`, which prints one crontab line for each job of `config/schedule.json`. Each line runs
     `python3 -m premarket schedule now --job "<name>"`, which runs the job's steps the same way.

   Start the agent only through these commands. They are the one runner the App uses too: it asks the switch in `config/flags.json`
   first, marks the run as one nobody watches, keeps it to this repo's own settings (not the machine's own Claude Code settings, helpers
   or connectors), refuses a Claude Code that is too old for the pinned models, and holds the job card's model and limits. A bare
   `claude -p` does none of that, so never put one in a scheduler. The switch fails closed: a flags file that is missing, or that does not
   say `"agent_enabled": true`, keeps the agent off. Use no flag that loosens permissions.
2. Keep every run: archive `runs/live/` by date (evidence, findings, drafts, approvals, scorecard) where the desk and audit can open it,
   with `runs/agent.log.jsonl`.
3. The desk decides each draft on To decide, reading the exact text: approve it, or reject it with a reason. That is the only daily human
   touch. Code records each decision for the feedback loops ("After the session" in `README.md`).
4. When a late file or a new alert arrives, the recheck runs (a scheduled job, or Recheck in the Engine room). It reports only what
   changed.
5. The desk keeps doing its manual checks and compares them with Today each morning.
6. The owner watches spend each week (B5). Run one morning with the agent switched off (B8), and check that Today still fills.
7. Keep the history (the firm's IT, once, then daily). The history is a database that only takes new rows, with the fingerprint of each
   row in the next one, so a record cannot be changed or removed without it showing. `run`, `recheck`, `approve`, `confirm`, `set`,
   `skill accept` and every scheduled job add what they wrote when they finish; a history that cannot be updated is one line on stderr and
   never changes the job. What runs outside a job is added by `python3 -m premarket history sync`: run it once more at the end of the day.
   - The live database, `history/history.db`, stays on the service host's own disk, and IT backs it up like any database. It cannot sit on
     write-once (WORM) storage, because SQLite rewrites its file in place. The folder is a setting, `config/history.json`.
   - Every day, `python3 -m premarket history seal` writes the rows added since the last seal to a new file in `history/sealed/`. A sealed
     file is never changed and never replaced. Copy each new file to write-once storage and keep it as long as compliance sets.
   - Every week, `python3 -m premarket history verify` says "History intact: N rows." and exits 0, or names the first row where the history
     breaks and exits 1. It checks the live database against every sealed file. A failed `verify` goes to the same person as a failed run.
   - The history keeps who, what, when and where (the file and the line), and the sha256 of the rows a check used. It never keeps a value
     from the desk's data, or a text that may quote one: a reason, a draft, a log line and a note are kept only as their sha256. To keep the
     text of the desk's notes too, a person first walls the history folder off from the agent (the guard's no-read list and the Read and
     Edit rules in `.claude/settings.json`, and their copies in `workshop/start/`), then turns on `KEEP_FEEDBACK_TEXT` in
     `premarket/ledger/sources.py`.

**Condition to move on:** `python3 -m premarket usage` says alive, people act on what the agent writes, and the agent has had three clean
runs on every answer-key line across several unseen days. An unseen day is one nobody tuned the agent on: `held_out` is one, and the desk
adds more from real mornings.

### Phase 4. Prove it and hand over (owner, about two weeks)

1. Score the agent on the real past days of phase 1 and on the unseen days: `python3 -m premarket score <day>`. Every line must pass;
   there is no blended score. The bar is three clean runs on every answer-key line across several unseen days, then a period beside the
   manual check, in which the desk keeps its own checks and reads each morning's difference. The owner decides when it is long enough.
2. Run `python3 -m premarket handover` and complete it. It lists what each of the 16 steps needs in production.
3. Take the rules, limits, routing, approval step, sign-in, data route and data terms through your model risk review.
4. Agree an incident process: who can pause the schedule or switch the agent off, and who is told when a run fails or is missed. Start
   from the job card's `if_late`.
5. The owner makes the go-live decision, then checks `python3 -m premarket usage --days 5` every week. A month after go-live, measure the
   minutes a person still spends each morning against the card's `target_minutes_after`.

## Moving the history to the firm's database

The history starts in SQLite, so nothing needs installing. A firm that keeps its records in Postgres, SQL Server or Oracle moves it there
without a rewrite, in four steps:

1. Create the table from the first section of `premarket/ledger/schema.sql`, "tables (portable)".
   It is plain SQL: one table, `history`, with TEXT and INTEGER columns, a primary key and a unique key on `table_name, record_key,
   replaces`. The body of a row is JSON text. Leave out the sections marked "SQLite only" (the pragmas, the
   triggers and the views): the database's own accounts do their work in step 2.
2. Give the App's account INSERT and SELECT on that table, and never UPDATE or DELETE (nor ALTER or DROP). That is what the triggers do in
   SQLite.
3. Load the sealed files in the order of their names, then the live rows after the last one. Each line of a sealed file is a row with its
   nine columns, as it is. Keep the fingerprints as they are, never work them out again: the code works each one out from the row's
   canonical JSON, so they are the same on any database.
4. Run `python3 -m premarket history verify` against it.

Every call to the database is in `premarket/ledger/history.py`, behind the small `Store` interface (open, append, rows, latest, tail,
writing, schema_problems, close). Your IT writes one class with those methods for its own driver
and picks it in `open_store`. Nothing else changes. The driver is your choice and your IT installs it. This repo adds no dependency.

## Changing it once it is live

- One change at a time, between runs, never during one. In Claude Code, `/extend-agent lesson` takes one miss from the score, proposes one
  change with its reason, and waits for a person to approve it.
- After any change, rerun the regression days and `held_out`. Keep the change only if no line of either score got worse.
- Before a model or Claude Code upgrade, rerun the regression days first (B6).
- When the agent misses a new kind of finding, a person adds an expected answer for it, so every later score checks it.
- Still to build: collecting the decision records into one lessons file the next run reads, and running the between-runs loop on a
  schedule. Until then a person runs it by hand with `/extend-agent lesson`.
- New checks, helpers and routes follow `docs/code-standards.md`, the recipes of `/extend-agent` in Claude Code and the samples in
  `examples/`.

## What not to do

- Do not loosen the permissions or edit the hooks to make a run pass.
- Do not let the agent send messages, approve drafts or act on a live system.
- Do not replace the reader or any check with a model.
- Do not change limits, routing or expected findings to match what the agent produced.
- Do not name a person as an owner in the routing table, or put a person's name in code.
- Do not copy a source's data into the repo or into `runs/`: keep the as-of time and the fingerprint.
- Do not run Practice, or its Terminal, on the service host.
- Do not take real decisions in the App before sign-in is in place.
