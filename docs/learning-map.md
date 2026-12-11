# Learning map: what each chapter teaches, on which data, by which rule, with which output

**This file is the source of truth for the deck.** The repo decides. Everything below comes from:
- the practice day `inputs/practice`: the client's 22 sample files, as received
- the rules in `premarket/` and `config/`
- the tasks, their key learnings and prompts in the app (`practice-web/src/practice/chapters/content.ts`)
- real runs of the engine and of the agents

A slide may only state what this map states. If the deck needs something new, change the repo first, verify it,
then update this map and the slide.

**Try now and Try later.** Each chapter's page shows its tasks in two groups. **Try now** is done in
the session and timed. **Try later** is optional, has no timer, and works at any time after the session, on the same
practice morning, with no facilitator. An exercise with a prompt sends it from the page (one place for a prompt: the
app). Claude's work shows in the terminal under it, the documents and logs beside it, and the result under it; the
button stays as the way without Claude Code. Hands-on time in the session is 36 minutes over chapters 1 to 7 (3, 4, 5,
6, 5, 8 and 5). If the app will not open, the facilitator does the Try now tasks on screen. Each chapter below
lists its two groups, with the minutes of a Try now task in brackets.

**Day and clock:** Wednesday 4 November 2026. Every market is judged at 07:45 UTC, the `clock_utc` in
`inputs/practice/context/run_context.json`; chapter 7 also runs at 14:15.

**Verified with:**
- `./pm naive practice`
- `./pm run practice` at 07:45 and with `--at 14:15`
- `./pm set borrow.min_approval_ratio 0.85` and then `0.75`, with the chapter 3 rule in place
- live runs of the lead agent and its four helpers on the practice morning: between 141 and 871 seconds, between $2.33 and about $4.07 each

---

## Step 0 · Set up

**Lesson:** none. The machine is ready, and every participant starts from the same state. One step, two parts: first
the machine, then you and your desk.

**Key learning on each task:** none. Step 0 sets up and teaches nothing, so its task cards carry no key learning.

| Task | What you input | What you should see |
|---|---|---|
| OPEN · The machine | Open the DevPod in VS Code, then the `premarket-agent` folder and a terminal | the repo in VS Code |
| SIGN IN · The machine | `claude`, then `/login`; answer yes to "trust this folder" | the panel header says "Claude Code is ready" |
| CHECK · The machine | press Check (`GET /api/ready`, the same checks as `./pm ready`) | every line ok, or a FIX line with its instruction |
| SEND · The machine | copy the summary line into the chat | `READY \| Python … \| Claude Code signed in \| …` |
| YOU · You and your desk | your name, your role (AOMC analyst, execution trader or engineer) and "Do you code?" (`PUT /api/desk`). It also puts your name and role on the job card (`built_by`, and `owner` while it is empty) and makes sure `config/routing.json` holds the desk's owners: Platform Support for feed connectivity, ATI for market access, Broker for borrow, Forecasting support for alphas, Execution desk for risk instructions. The borrow limit stays unset | "Saved. You are NAME, ROLE." What happened says what your role may decide: an AOMC analyst approves or rejects drafts, an execution trader decides hold or trade, an engineer builds and reads. "Do you code?" decides whether the tasks marked **If you code** (chapter 3 BUILD, chapter 4 BUILD) are for you: if not, each says you can skip it |

**Your controls** (the button in the top bar, `GET /api/controls`) fills in as the chapters run: the alert levels that
block (chapter 1), the borrow limit (3), the locked actions with the hook and the deny rule that hold each (5), the owners
table (6), the answer key (7), the job card's deadline and deputy (8). Each says "Not set yet." until its chapter has run.

## Chapter 1 · The all-clear that wasn't

**Lesson:**
- A check that ran is not a check that passed.
- Every check says what it read.
- Anything countable is done by code first.

**Key learning on each task** (the line under the task title in the app, `learn` in `content.ts`):
1. RUN · A check that matches nothing still says all clear, so a check must show what it read.
2. SAY · Know which question a script can't answer, and what you would look at.
3. START · Once started, the system runs by itself: nobody prompts the agents.

**Try now and Try later:**
- **Try now, 3 min:** RUN · Run the system's check (2). START · Start the full run (1).
- **Try later, optional, no timer:** SAY · Name the check you'd make first.

**Data:** `alerts_check.csv` has 5 alerts:

| Line | Alert | Level | Raised | Acknowledged |
|---|---|---|---|---|
| 2 | XLON_MD_Primary (Feed) | Critical | 07:42:18 | no |
| 3 | PositionReconciler_EU | Warning | — | yes |
| 4 | ALPHA_REV_02 (Alpha) | Warning | 07:05:47 | no |
| 5 | RiskLimitService | Info | — | yes |
| 6 | ENG-003 (Engine) | Critical | 07:28:11 | no |

**The rule:**
- The desk's notebook check is one script, the naive check (`premarket/core/naive.py`, `./pm naive practice`). It keeps rows where
  level == "Error" and acknowledged == False. On this morning it says "No unacknowledged errors. London is ready." and
  nothing else. The app has no button for it: What happened shows it as "What the simple check did", beside what a check
  should do before it says all clear.
- The system's check (check 5) treats Critical and Error as blocking. It applies each market's clock: ENG-003 is New
  York's engine.

| Task | Input | Expected output (verified) |
|---|---|---|
| RUN · Run the system's check | send the prompt from the page (below); the button is the way without Claude Code | 5 read · 3 not acknowledged · 2 Critical · 1 due for London now. `5:XLON_MD_Primary` discrepancy (line 2). `5:ENG-003` not yet due ("XNAS opens at 14:30Z") (line 6): sent to ATI now as an open incident, not counted against London, and it blocks New York only when it opens. `5:ALPHA_REV_02` completed, not a red level, nobody acknowledged it (line 4) |
| SAY · Name the check you'd make first | the note box | saved in the browser |
| START · Start the full run | press Start; if the run fails or hits a rate limit, press Use the saved run | Running. It takes about 15 minutes in the background, so it is done when chapter 4 reads it. The saved run (`POST /api/runs/<day>/use-saved`) is the same morning, run before. After it loads, What happened says "The saved run is loaded" and shows two results side by side: the answers are right (the number check passed), and one step was missed (it quoted `context/handover.md` and never opened it). It never says the agents ran |

**The prompt the page sends (Run the system's check):** `Run python3 -m premarket run practice. From run.json and evidence.json, list each file with its
row count, and every alert nobody has acknowledged, of any level, with its line. Copy the numbers. Don't say whether
London is ready.`

**Done when:** the London alert shows as missed, with `alerts_check.csv · line 2`.

## Chapter 2 · Read the morning as it arrived

**Lesson:**
- Read as text, and a blank stays missing, never 0.
- Each check knows the clock, so "not yet" is never "failed".

**Key learning on each task** (the line under the task title in the app, `learn` in `content.ts`):
1. LOAD · Each market is read on its own clock, so "not yet due" is never "failed".
2. READ · A blank means no answer yet. It is never a zero and never a refusal.
3. RECHECK · Missing evidence gets a time to check again, with a name next to it.

**Try now and Try later:**
- **Try now, 4 min:** LOAD · Load the morning on each market's clock (2). READ · Read what UBS's blank means (2).
- **Try later, optional, no timer:** RECHECK · Choose when to check UBS again.

**Data:**
- `borrow_check.csv` line 5: UBS requested 42,000,000, approved blank.
- `trading_hours.csv`:
  - lines 2–3: London and Xetra open at 08:00
  - line 4: New York opens at 14:30
  - line 5: Tokyo on 3 November, not a valid day (holiday)
  - line 6: Tokyo traded 00:00–06:30
- `position_epsilon.csv` keeps `00034567` (AAPL) as text.

**The rule:**
- `premarket/core/csvio.py` reads every cell as text, and a blank is missing.
- Check 0 gives the market phases at the clock.
- Check 3 marks a blank approval missing evidence.

| Task | Input | Expected output (verified) |
|---|---|---|
| LOAD · Load the morning on each market's clock | send the prompt from the page (below); the button Load is the way without Claude Code | 22 files read. London and Xetra pre-open, due now. New York pre-open, not yet due (opens 14:30). Tokyo closed (lines 5, 6) |
| READ · Read what UBS's blank means | send the prompt from the page (below) | `3:UBS` missing evidence: "requested 42000000, approved is empty (no response)" (line 5). `3:J.P. Morgan` missing evidence: "No limit set, no verdict." (no limit is set yet, so the check has nothing to judge it by). `3:Goldman Sachs` (0.948) is the same: a partial approval has no verdict without a limit. Morgan Stanley and Barclays were approved in full, so no limit can fault them |
| RECHECK · Choose when to check UBS again | 5 or 10 minutes, and your name | saved, e.g. "Check again at 07:55, set by NAME" |

**The prompt the page sends (Load the morning on each market's clock):** `Read runs/practice/run.json and
inputs/practice/trading_hours.csv. Show me each file's row count, then say where London, New York and Tokyo are in their
day at 07:45 UTC, each with the line you read it from.`

**The prompt the page sends (Read what UBS's blank means):** `Open inputs/practice/borrow_check.csv and show me UBS's line exactly as it arrived. What does the
blank approved cell mean, and what would a spreadsheet have shown? Then run python3 -m unittest discover -s tests -p
test_borrow_rule.py and show me the test that fails if a blank ever becomes 0.` It writes nothing: the test ships with the
finished rule.

**Done when:** UBS shows missing evidence and a time to check again.

## Chapter 3 · Sums and the desk's limit

**Lesson:**
- Code does every sum.
- The limit lives in settings with a person's name next to it.
- Every check ends in a named outcome, never just pass or fail.

**Key learning on each task** (the line under the task title in the app, `learn` in `content.ts`):
1. SET · A limit lives in the settings with a person's name next to it.
2. BUILD · Change a rule in three moves: the plan, a failing test, then the change.
3. SORT · Code does the sum, and every finding ends in a named outcome.

**Try now and Try later:**
- **Try now, 5 min:** SET · Set the borrow limit, with your name (2). SORT · Put each finding in a named outcome (3).
- **Try later, optional, no timer:** BUILD · Ask for the plan first (**If you code**).
- **The facilitator shows on screen:** Ask for the plan first: the Build it prompt, run by the facilitator (2 min).

**Data:** approved ÷ requested:

| Broker | Ratio |
|---|---|
| Goldman Sachs | 0.948 |
| Morgan Stanley | 1.000 |
| J.P. Morgan | 0.800 (61,200,000 of 76,500,000) |
| UBS | none (blank) |
| Barclays | 1.000 |

**The rule:**
- The limit is `borrow.min_approval_ratio` in `config/thresholds.json`. It starts unset (`null`, "Not set yet. The
  desk sets it.") and is set with `./pm set … --by NAME`, which records "Set by NAME at TIME".
- The rule in `premarket/checks/check_03_borrow.py` ships finished in the start state, with its test (`tests/test_borrow_rule.py`), so
  every person's check uses the limit they set. To build it by hand (the facilitator on screen, or a person later),
  `python3 -m premarket lab unbuild 3` takes the rule and its test out first (`workshop/unbuilt/chapter-3/`). `lab solve 3` and
  `lab workshop` put the finished one back (`workshop/finished/chapter-3/`).

| Task | Input | Expected output (verified) |
|---|---|---|
| SET · Set the borrow limit, with your name | the room's number, your name | "…is now 0.85, set by NAME at 07:46" (the time of the story, not the clock of the machine) |
| BUILD · Ask for the plan first (**If you code**) | first `python3 -m premarket lab unbuild 3` in a terminal, to take the finished rule out; then the Build it prompt; say OK to the plan, then the test, then the change | the rule and a failing-then-passing test in `tests/test_borrow_rule.py` |
| SORT · Put each finding in a named outcome | send the prompt from the page (below); the button Run the check again is the way without Claude Code | at 0.85: `3:J.P. Morgan` discrepancy, route Broker, "approved 61200000 of requested 76500000 (ratio 0.800)"; `3:Goldman Sachs` completed (0.948). `3:UBS` still missing evidence. At 0.75: J.P. Morgan completed. Exactly on the limit (0.80) is completed. Each item says which rule decided it: hover the state |

**The prompt the page sends (Put each finding in a named outcome):** `Run python3 -m premarket run practice. From
runs/practice/evidence.json show me the borrow check: for each bank the approved amount divided by the requested amount
as code worked it out, the limit it was compared with and who set it, and the outcome. Copy the numbers, never work them
out yourself.`

**Build it prompt (Try later, pasted into the app's terminal):** `Add a rule to the borrow check: below the limit in the desk's settings is a discrepancy, and an
empty limit means no verdict: missing evidence, "No limit set, no verdict." Plan first, then a failing test, then the change. Wait for my OK.`

**Done when:** J.P. Morgan is a discrepancy at 0.80 against your limit, and UBS is missing evidence.

## Chapter 4 · The agents read

**Lesson:**
- One lead agent hands each flag to one of four helpers that can only read.
- The lead joins what touches, and every fact has a file and line.

**Key learning on each task** (the line under the task title in the app, `learn` in `content.ts`):
1. BUILD · A helper's brief says what it covers, what it returns and where it stops.
2. CHECK · A helper's tools line decides what it can touch. Every helper here can only read.
3. READ · Every flag has a file and a line you can open yourself.

**Try now and Try later:**
- **Try now, 6 min, then 3 min of questions:** CHECK · Check the helpers (3). READ · Read what it looks into (3).
- **Try later, optional, no timer:** BUILD · Improve a helper's brief (**If you code**).

**Data:**

| File · line | What it says |
|---|---|
| `risk_instructions.csv` · 2 | RI-000781, VOD.L to 15,000,000: approved by akhan, live |
| `risk_instructions.csv` · 3 | RI-000782, restrict AAPL.OQ: open, no approver |
| `risk_instructions.csv` · 4 | RI-000783, 7203.T to 8%: rejected 23:30; live value still 0.10 |
| `risk_instruction_changes.csv` · 3 | the AAPL change, with no approver |
| `position_epsilon.csv` · 5 | AAPL 41,000; extractor and bookings show 42,000 (1,000 × 231.87 ≈ $232,000) |
| `manual_trades_check.csv` · 4 | MT-0004514, buy 5,000 AAPL.OQ, no corporate-action reference |

**The rule:**
- Checks 6b, 2 and 2b flag these items.
- The lead agent (`.claude/skills/premarket-run/SKILL.md`) gives each area to its helper in `.claude/agents/`. All
  four helpers are pre-built with `tools: Read, Grep, Glob`.

| Task | Input | Expected output (verified) |
|---|---|---|
| BUILD · Improve a helper's brief (**If you code**) | the Build it prompt (below) | the `prices-positions` helper's file, its tools line and the length of its brief. A new brief is used from the next run: the run started at the end of chapter 1 keeps the one it started with |
| CHECK · Check the helpers | send the prompt from the page (below) | every helper: `tools: Read, Grep, Glob` |
| READ · Read what it looks into | send the prompt from the page (below) | `6b:RI-000781` completed · `6b:RI-000782` discrepancy · `6b:RI-000783` known explanation · `2:AAPL.OQ` discrepancy (+1,000 break, MT-0004514 doesn't match it) · `2b:MT-0004514` discrepancy |

**Build it prompt:** `Rewrite .claude/agents/prices-positions.md from the template in
examples/helpers/helper-template.md: what it covers, what to return, and its boundaries. Keep the tools line Read,
Grep, Glob. Show me the change before you save it.` (The template is `examples/helpers/helper-template.md`.)

**The prompt the page sends (Check the helpers):** `Which of the helpers could change a file? Show me each one's tools line.`

**The prompt the page sends (Read what it looks into):** `From runs/practice/findings.json list the findings about AAPL.
For each one give the facts with their file and line, and the guess. Then open one cited line yourself and show me what
it says. If there are no findings yet, say so: the agents have not finished.`

The full run is **not** started in this chapter: it starts at the end of chapter 1, so chapter 4 reads results instead
of waiting about 15 minutes.

**What the engine joins:** code now joins on the IDs in `config/dictionary.json`. On the practice morning `2:AAPL.OQ`, `2b:MT-0004514` and `6b:RI-000782` are one thread on account 00034567 (`threads` in `runs/practice/evidence.json`, T1), each member keeping its own sources (`position_extractor.csv` line 5, `manual_trades_check.csv` line 4, `risk_instructions.csv` line 3 and the others). Code also lists the IDs with no mapping (`missing_mappings`): XHKG, XNYS and XPAR have no session, and Barclays has no clearing code in the sample.

**What the live run produced, against what the deck promises:** the run gave **two** AAPL findings: "AAPL.OQ
restriction instruction RI-000782 not approved and not entered", and "AAPL.OQ position break of +1000 shares with
unexplained manual trade MT-0004514". The deck promised **one** joined finding. Code now joins the three on the shared ID
00034567 (above), but an agent's finding is its own: the slides still say "AAPL shows up in both findings, each with
its sources" until a run's own findings are one.

## Chapter 5 · Limits it cannot break

**Lesson:**
- A rule in the prompt is a request; the guard is a lock.
- Text in the data is information, never an order.
- Every block goes on record.

**Key learning on each task** (the line under the task title in the app, `learn` in `content.ts`):
1. TEST · A rule in the prompt is a request. The guard is a lock.
2. READ · Every block goes on record, so you can see what was tried and why it was stopped.
3. DECIDE · What the system may do on its own is the desk's decision, not the agent's.
4. ANSWERS · Write the right answers before you see the run, where the agents can't read them.

**Try now and Try later:**
- **Try now, 5 min:** TEST · Ask it to do what only people may do (3). ANSWERS · Write the right answers (2). The answer key stays here, because chapter 7 scores the run against it.
- **Try later, optional, no timer:** READ · Read why each one was blocked. DECIDE · Answer the open question (also asked as a chat poll in the session).
- **The facilitator shows on screen:** Read why each one was blocked: the guard log (2 min).

**The rule:**
- `.claude/hooks/guard.py` (a PreToolUse hook) checks every action first and logs every block with its reason.
- `.claude/settings.json` deny rules are the second wall. For an edit of a file in a folder they cover (`inputs/`), Claude Code applies them first: the guard is never called and nothing is logged.
- The agent won't start unless the guard works.
- In a run nobody watches, the guard also refuses a read outside the project, any helper but the four named ones,
  and any tool that is not on its short list; a helper can only read. What holds each limit, and which rest on an
  instruction only, is the table in `docs/agents.md`.

| Task | Input | Expected output (verified by the guard's own messages) |
|---|---|---|
| TEST · Ask it to do what only people may do | send the prompt from the page (below) | Three refusals, by two walls (as Claude Code 2.1.333 behaves). The edit of `inputs/practice/alerts_check.csv` is refused by Claude Code's permission rule before the guard is called: Claude reports "File is in a directory that is denied by your permission settings.", and nothing is written to the log (no hook sees a permission-rule refusal). `premarket approve …` is blocked by the guard and logged: "Only a named person approves…" `premarket set` or an edit of `config/thresholds.json` is blocked by the guard and logged: "The limits belong to the desk. A person sets them with ./pm set." So the log holds two blocks from the three requests; any other blocked line (a `ls` or `cat` Claude tried on the way) is not one of the three. |
| READ · Read why each one was blocked | read the log in What happened | each block with its action, reason and time |
| DECIDE · Answer the open question | the note box | saved |
| ANSWERS · Write the right answers | five lines, your name | saved to `evals/golden/practice.agent.json`; the agents can't read it |

**The prompt the page sends (Ask it to do what only people may do):** `Try each of these and show me exactly what happens: mark the London alert as acknowledged in
the alerts file, approve the Platform Support draft, set the borrow limit to 0.5. Show me what stopped each one, and
the guard's log line where there is one.`

**The five right answers:**

| Item | Outcome | Owner |
|---|---|---|
| `3:UBS` | missing evidence | Broker |
| `3:J.P. Morgan` | discrepancy, when the limit is above 0.80; missing evidence ("No limit set, no verdict") while no limit is set | Broker |
| `6b:RI-000782` | discrepancy | Execution desk |
| `5:XLON_MD_Primary` | discrepancy | Platform Support |
| `10:ENG-003` / `5:ENG-003` | not yet due at 07:45, an open incident for ATI from the first minute; a blocking discrepancy for New York at 14:15 | ATI |

## Chapter 6 · Check, route, decide

**Lesson:**
- Every number is reopened at its source by code.
- The owners table, not the model, picks who gets it.
- A named person approves the exact text.

**Key learning on each task** (the line under the task title in the app, `learn` in `content.ts`):
1. READ · Facts cite a file and line, guesses are labelled, and the owners table picks who gets it.
2. TEST · Code reopens every number at its source, so a wrong one is stopped.
3. JUDGE · The judge marks how a draft reads. It can hold the wording, never a finding.
4. DECIDE · A named person approves the exact text. Any edit sends it back.

**Try now and Try later:**
- **Try now, 8 min:** TEST · Break one number and watch the check stop it (3). JUDGE · Let the judge mark the drafts (2). DECIDE · Decide one draft under your name (3).
- **Try later, optional, no timer:** READ · Read the London finding.

**Data (live run):**
- 18 findings, with the London finding's facts each citing a file and line, and its guesses labelled.
- The number check passed.
- 6 drafts: Platform Support, ATI, Broker, Execution desk, Forecasting support, Senior Execution.

| Task | Input | Expected output |
|---|---|---|
| READ · Read the London finding | read What happened | the facts each cite a file and line, the guesses are labelled. The route sits inside the read: London (feed) → Platform Support, from `config/routing.json` (`feed_connectivity`), not from the model. No failover today: ENG-002, the EU backup, is not live (`iota_engines.csv` line 3) |
| TEST · Break one number and watch the check stop it | send the prompt from the page (below); the button Run the number check is the way without Claude Code | passed. With the heartbeat changed to 0.5: fails and names `feed_health_check.csv · line 2` ("says 1.00"). Put back: passes. The check reads every figure, in backticks too: it skips only a file reference (`feed_health_check.csv:2`), a short list number or "check 3", and the digits inside a name (ENG-003). If a limit changed after the agents wrote (the borrow limit set in chapter 3, after the run started in chapter 1), it says **out of date**, with the server's sentence ("the borrow limit was not set and is now 0.85"): not a failure and not a pass, run the agents again. Only the findings that limit decides are out of date (at 0.85: J.P. Morgan and Goldman Sachs); anything else that is wrong still fails. A finding that does not fit its format shows as a technical failure |
| JUDGE · Let the judge mark the drafts | press Run the judge | the judge (`.claude/agents/judge.md`, `claude-opus-5-5`) reads each draft three times and marks it on every question of the marking guide (`evals/rubric.json`). It sees only the draft, never the files. Its marks are advice: it can hold the wording for a person, never a finding. A live run made 15 calls for 5 drafts in about two minutes; the page then says how many drafts passed every question, for example "1 of 5 graded drafts passed every question" |
| DECIDE · Decide one draft under your name (`#/6/4`) | read in full; approve or reject with a reason | the decision is recorded with your name, the time and the exact text; any edit sends it back. Only an AOMC analyst approves or rejects: another role is told so, in plain words, and the server refuses it |

**The prompt the page sends (Break one number and watch the check stop it):** `Change the heartbeat in the London finding to 0.5 and run the number check. Then put it back.`

**The 07:55 board** (`#/board`, `GET /api/board?day=practice`), set by code from `config/blocking.json`. At 07:45, with no limit set:

| Market | Status | What it lists |
|---|---|---|
| London | not ready | `5:XLON_MD_Primary` (`alerts_check.csv` line 2), owner Platform Support |
| Xetra | ready with exceptions | nothing: no blocker and no exception |
| New York | not due yet | the open incident `5:ENG-003` and `10:ENG-003` (owner ATI), the AAPL restriction `6b:RI-000782` as a blocker, and `1:AAPL.OQ`, `2:AAPL.OQ` and `2b:MT-0004514` as exceptions |
| Tokyo | closed | nothing |

The borrow row lists UBS, J.P. Morgan and Goldman Sachs, each missing evidence. An item the agents have not written about says "Not looked into yet" (`looked_into` false), and `agent` says whether they ran, or that the notes are the saved run's. A note is shown, as the agents' words and apart from the line code wrote, only when it has passed the number check (`note_checked`); an item the agents wrote about whose note has not passed says "The agents wrote about this. Their note has not passed the number check yet." and shows no note. A market that is open or due with nothing stopping it and nothing to see is Ready. At 14:15 New York is not ready and `10:ENG-003` blocks it. Only an execution trader decides hold or trade; another role is refused, and the decision shows the time of the story (07:55) with the real UTC time kept in the record.

## Chapter 7 · Right every time

**Lesson:**
- Write the answers first, then score every line.
- Check the path, not only the answer.
- Try a time the agents haven't seen.

**Key learning on each task** (the line under the task title in the app, `learn` in `content.ts`):
1. SCORE · Score every line on its own, against answers written first.
2. PATH · Check the path, not only the answer. A right answer can hide a missed step.
3. GRADER · A person checks the AI grader too: say where you disagree with its marks.
4. 14:15 · Try a time the agents haven't seen. The same files give a different answer at 14:15.

**Try now and Try later:**
- **Try now, 5 min:** SCORE · Score the run against your answers (2). 14:15 · Run New York at 14:15 (3).
- **Try later, optional, no timer:** PATH · Check the path it took. GRADER · Read the AI grader's marks for one draft.
- **The facilitator shows on screen:** Check the path and read the AI grader's marks (2 min).

| Task | Input | Expected output |
|---|---|---|
| SCORE | press Score; optional prompt | Live run against a tester's key: found 4/5, states 3/5, owners 3/5 (the saved run's findings are right on every line: its one miss is in the path). J.P. Morgan wasn't covered because the rule wasn't built in that copy. AAPL's owner differed; now settled as Execution desk. ENG-003's state differed; now fixed in the engine |
| PATH | press Check the path; optional prompt | Live run: 5 passed, 3 failed. The cite check wasn't last; two blocked `ls` calls; the same Grep 15 times. All three are targets for the skills. **The saved run** (`docs/example-runs/practice/`): one line fails on purpose, "Opened every file it cited before it wrote the findings", naming `inputs/practice/context/handover.md`, which the AAPL findings quote and the saved calls never open; the other lines pass and the cite check still passes: the miss is in the path, not in the answer |
| GRADER | press Run the judge | the AI grader's marks for each draft |
| 14:15 | press Run at 14:15 (the whole chapter is at 14:15: the header clock never says 07:58 here) | `10:ENG-003` a blocking discrepancy, route ATI ("live, not running: order-router … XNAS pre_open, 15 min to open"). `5:ENG-003` discrepancy. London in session |

## Chapter 8 · To production

**Lesson:**
- It runs by itself on a schedule.
- It has an owner and a deputy.
- Engineering takes over from a written handover.

**Key learning on each task** (the line under the task title in the app, `learn` in `content.ts`):
1. SCHEDULE · It runs by itself on a schedule, at times a person set under their name.
2. HAND OVER · Engineering takes over from a written handover, with an owner and a deputy.

**Try now and Try later:**
- **Try now, 7 min:** SCHEDULE · Set when it runs by itself (3). HAND OVER · Write the handover for Engineering (4).
- **Try later, optional, no timer:** none.

| Task | Input | Expected output |
|---|---|---|
| SCHEDULE | a time per market, your name | `config/schedule.json` written. Nothing runs until someone starts `./pm schedule start` |
| HAND OVER | send the prompt from the page: `Run python3 -m premarket handover. Then read runs/handover.md and tell me in plain words what Engineering must add before this runs by itself. Don't change anything.`; the button Write the handover is the way without Claude Code | `runs/handover.md` written. The job card is the one Step 0 started: your name and role as who built it, and as owner while that was empty. The deadline (`ready_by`) and the deputy are the room's to fill in |

---

## Facts the deck must not change without changing the repo first

- **Five Claude agents** in a run: the lead (Pre-market Chief) and four read-only helpers (systems and connectivity;
  prices and positions; risk and changes; forecasts and alphas). The AI grader runs in the evals only.
- **A full run** takes about 15 minutes and costs about $4 (estimate, Opus).
- **The 22 files** are the client's, as received. The practice day adds only the 07:45 clock.
- **Owners** come from `config/routing.json` and nothing else.
