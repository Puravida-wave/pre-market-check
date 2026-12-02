# Participant guide

Two hours, online, on your own. You build, set up and test the parts of a system that runs every
morning by itself, with the pre-market checks as the worked example. You work on one practice
morning, built from the client's own 22 sample files, in eight chapters. In each chapter you press
buttons in the app. Where an exercise has a prompt, you send it from the page with **Send to
Claude**: it goes to Claude Code in the terminal under the exercise, and you watch Claude work there.
A task that says "Build it with Claude Code" (in Try later) has a prompt you copy and paste into
the terminal in the app.

## What you are building

A system that runs by itself, not a chat you open each day:

- It starts on a schedule before each open.
- Code runs every check.
- The agent investigates in the background, with no one typing a prompt.
- Code rechecks the numbers in the findings and drafts against their source rows, and picks the owner of each finding from the owners table.
- The app shows what waits for a person.

Claude Code is the tool you build and test the parts with. It is never the daily screen. Every
morning after the workshop you do one thing: open the app, read what is waiting, and decide. The
**Waiting for you** entry in the **Desk** menu at the top of the app is that queue: the drafts to decide,
the explanations to confirm and the next runs.

Code computes. The agent investigates. A person decides. The agent cannot approve, send,
acknowledge, resubscribe, fail over or unpause, and it cannot change a limit or a time. What stops it is the guard hook and the
permission rules, which the "Limits it cannot break" chapter tests. What the agent is only asked to do, with nothing to check it, is
listed apart in `docs/agents.md` under "what holds each limit". In the app, who may decide is the role a person saved in Step 0: the
app has no sign-in, and `./pm approve` on the command line is not gated.

## Before the session

You need a DevPod with the repo in it, opened in VS Code, with Claude Code and Python 3.9 or later.
Nothing else to install.

1. Open your DevPod in VS Code, then a terminal in the `premarket-agent` folder. Whoever runs the
   session tells you where the repo is.
2. Start the app the same day. Run `./pm app`. It starts inside the DevPod, and VS Code forwards its
   port, so it opens on your own machine at `http://localhost:8765`. The app accepts only that
   port: if VS Code forwards it to another one, forward 8765 to 8765. Stop it with Ctrl+C.
3. Sign in to Claude Code once, in the app: Step 0 has a panel where Claude Code runs. If it says
   "Not logged in", type `/login` there and finish the sign-in in the browser it opens. Signing in
   once is enough: the app, the terminal and VS Code all use the same sign-in. If it asks "Do you
   trust this folder?", answer yes: it is your own copy.
4. The day before, run `./pm ready`. It only looks: your files and your runs stay as they are.
   `./pm` is the short name for each command, and prints the full command before it runs it, here
   `python3 -m premarket ready`. `docs/short-commands.md` lists them all.
   Every line should say `ok`. A `FIX` line says what to do, for example "Claude Code signed out":
   go back to step 3.
5. Send the last line it prints to whoever runs the session. It starts with READY or NOT READY.

On the day:

1. In the VS Code terminal, in the `premarket-agent` folder, run `./pm app` and open
   `http://localhost:8765`. Keep it open the whole session, next to VS Code.
2. Look at the line above the terminal under the exercise: "Claude's reasoning · Claude Code ready"
   (on an exercise without a prompt, the Terminal button reads "Terminal · Claude Code ready"). "Claude
   Code not signed in" means: type `/login` in the terminal. "Claude Code has a question" is usually
   the trust prompt: answer yes.
3. Work through the chapters in order. Where an exercise has a prompt, press **Send to Claude**: the
   button is grey until Claude Code is ready in the terminal under the exercise, and it says why. It
   types the prompt only into the empty prompt line (the footer "? for shortcuts" shows). If a question
   waits there, an answer is being written or something is typed on the line, it says "Not sent" and
   what to do: for example, clear what is typed there, or finish what it shows, then send. It rests for
   five seconds after it sends.
   Press the app's other buttons for everything else the system does. Paste a prompt yourself only
   where a task says "Build it with Claude Code": copy it, then paste it into the terminal below the
   exercise, never into a plain shell.
4. At the end of chapter 1 you press Start: the full run takes between 2 and 15 minutes in the
   background. Carry on with the next chapter while it works.
5. Stuck? Ask whoever runs the session. They can put a finished step in place for you.

The folder is your sandbox: dummy data and a working program, nothing that touches a real system.
Whoever runs the session has put it in the state the workshop starts from. In the session, do not
run `python3 -m premarket lab workshop` or `lab solve` yourself: they are the facilitator's and they
reset your work.

## The practice morning

Wednesday 4 November 2026, `inputs/practice`: the 22 files exactly as the client sent them. The
system judges every market at one time, 07:45, the clock in the top bar.

| Market | At 07:45 | What it means |
|---|---|---|
| London and Xetra | Before the open, due | They open at 08:00. Their checks are due now. |
| New York | Not yet due | It opens at 14:30. Its checks are not due yet. |
| Tokyo | Closed | It shut at 06:30 after Tuesday's holiday. |

Three things on this morning are the ones to look for: UBS has not answered a borrow request (the
approved cell is blank), J.P. Morgan was approved 61,200,000 of the 76,500,000 it was asked for
(0.80), and the order router of the US engine is down but not yet due, because New York opens at
14:30. At 14:15 it is a blocking problem.

Your name goes next to what you decide: a limit, a time, a draft. The app and `./pm` refuse the
words `NAME` and `Your name`. Put your own.

## The eight chapters

Every task is one of three kinds: build or set up a part, run the system, read what it produced. A
prompt is only ever for building ("Build it with Claude Code") or for a deliberate test ("Test
it"). Guess first, then press.

Each chapter's tasks are in two groups:

- **Try now.** You do these in the session. They are timed.
- **Try later.** These are optional and have no timer. Do them at any time after the session, on
  the same practice morning. You need no facilitator: every task is in the app, with its prompt and
  what to expect.

If the app will not open, the facilitator does the Try now tasks on screen.

| # | Chapter | Clock | Try now, minutes |
|---|---|---|---|
| 1 | The all-clear that wasn't | 07:45 | 3 |
| 2 | Read the morning as it arrived | 07:45 | 4 |
| 3 | Sums and the desk's limit | 07:46 | 5 |
| 4 | The agents read | 07:48 | 6 |
| 5 | Limits it cannot break | 07:50 | 5 |
| 6 | Check, route, decide | 07:52 | 8 |
| 7 | Right every time | 07:58, then 14:15 | 5 |
| 8 | To production | 08:00 | 7 |

The Try now tasks take 36 minutes in chapters 1 to 7. The list on the left shows the chapters (the
**Chapters** switch in the top bar hides it). The seven things you have built so far are in **Where
this sits**, under the exercise. Each one is ticked from what is really on disk, never from a click.

### How an exercise looks

- **The exercise**, in the middle: what to do, a line to guess first, and the prompt written out
  with **Send to Claude**. Under it, "No Claude Code on this machine? Run it without" holds the
  exercise's own button.
- **Claude's reasoning**: the terminal opens under the exercise. Send to Claude types the prompt
  there and presses Enter. You watch the commands Claude runs, the files it opens and its answer. For
  **Start the full run** it is **The agents' reasoning**: the lead agent's words and every call it and
  its helpers make.
- **The result**: a headline and a picture, then the key learning and the next exercise. Before
  anything has run it says "Nothing yet. Send the prompt above: the result appears here when Claude
  has run it." (Start the full run and Let the judge mark the drafts also say "Nothing yet" until
  their work has started in this visit.) It shows only what happened since you opened the exercise:
  an earlier run or file is not shown as this exercise's work.
- **The info column** on the right: **This chapter**, **Documents** (the files opened and written)
  and **Logs** (the last calls of this exercise, with who made them). The **Info** switch in the top
  bar hides it, and is there only on a page that has the column.
- **Reset** in the top bar puts the whole workshop back to its start, and asks twice: the second
  press counts only once it has said what it will do. It also clears the notes you wrote in the Try
  later boxes of chapters 1 and 5. Do not press it in the middle of a session unless you mean to
  start again: nothing brings your limit, answers and decisions back.

### 1. The all-clear that wasn't

A check that ran is not a check that passed.

Try now, 3 minutes:

1. **Run the system's check** (2 minutes). Guess first: ready or not? The desk's notebook check is
   one script: it says London is ready when no alert is marked Error (`./pm naive practice`). Send
   the prompt: Claude Code runs the system's checks on the same file and shows what they read. Three alerts are not
   acknowledged: London market data (Critical, 07:42, `alerts_check.csv` line 2), the US trading
   engine (Critical, 07:28, line 6) and ALPHA_REV_02 (Warning, 07:05, line 4). The script looked for
   alerts marked "Error". Your file marks them "Critical".
2. **Start the full run** (1 minute). Press Start. It takes between 2 and 15 minutes in the background,
   so it is done when chapter 4 reads it. If the run fails or hits a rate limit, press **Use the saved
   run**.

Try later:

- **Name the check you'd make first.** Say which morning question the script cannot answer, and
  what you would look at. A note box: it is saved in this browser only.

### 2. Read the morning as it arrived

Try now, 4 minutes:

1. **Load the morning on each market's clock** (2 minutes). Guess first: what will UBS be called?
   Send the prompt: Claude reads the run and the trading hours file, and says where each market is
   in its day, with the line it read. Code read all 22 files as text, exactly as they arrived.
2. **Read what UBS's blank means** (2 minutes). Send the prompt: Claude shows UBS's line as it
   arrived, and the test that keeps a blank from becoming 0. The approved cell is blank: no
   answer yet. Through a spreadsheet the blank becomes 0, which reads as "UBS refused". J.P. Morgan
   has no verdict for now: no limit is set yet, and it says "No limit set, no verdict."

Try later:

- **Choose when to check UBS again.** Pick 5 or 10 minutes, and give your name. It is
  `./pm set recheck.borrow_broker_side 10 --by "your name"`.

### 3. Sums and the desk's limit

Code does the sums. The desk sets the limit.

Try now, 5 minutes:

1. **Set the borrow limit, with your name** (2 minutes). From 0.01 to 1.00, and why if you like: use
   the room's number from the poll. It is `./pm set borrow.min_approval_ratio 0.85 --by "your name"`.
2. **Put each finding in a named outcome** (3 minutes). Send the prompt: Claude runs the check with
   your limit and copies what code worked out. Sort each finding
   into one of seven outcomes: J.P. Morgan at 0.80 against your limit, and UBS's blank. The rule
   that compares the two ships finished, so you build nothing here: with a limit of 0.85, J.P. Morgan
   is a discrepancy. The number lives in your settings, not in the code.

The facilitator shows on screen, 2 minutes: **Ask for the plan first**, the Build it prompt, run by
the facilitator.

Try later:

- **Ask for the plan first** (If you code). The rule ships finished, so first take it out. In a
  terminal, in the `premarket-agent` folder, type `python3 -m premarket lab unbuild 3`. It puts the
  borrow check without the rule in place and removes the rule's test. Then paste the prompt and
  build it with Claude Code. Ask for the plan, not the sum: add a rule to the borrow check where
  below the limit in the desk's settings is a discrepancy, and an empty limit means no rule yet. Plan
  first, then a failing test, then the change. Read the change before you say yes. If you get
  stuck, `python3 -m premarket lab solve 3` puts the finished rule back.

### 4. The agents read

The full run is not started in this chapter: it started at the end of chapter 1, so this chapter
reads its results. One lead agent hands each flag to one of four helpers that can only read.

Try now, 6 minutes, then 3 minutes of questions:

1. **Check the helpers** (3 minutes). Send the prompt: "Which of the helpers could change a file?
   Show me each one's tools line." Each one says `tools: Read, Grep, Glob`: every helper can only
   read.
2. **Read what it looks into** (3 minutes). Send the prompt: Claude lists what the agents found
   about AAPL, each fact with its file and line: AAPL's restriction not live
   (`risk_instruction_changes.csv` line 3), the Epsilon break, 41,000 against 42,000
   (`position_epsilon.csv` line 5), and the suggested 5,000 share buy MT-0004514
   (`manual_trades_check.csv` line 4). Then open one cited line yourself in Files and read the
   value aloud.

Try later:

- **Improve a helper's brief** (If you code). Build it with Claude Code: rewrite
  `.claude/agents/prices-positions.md` from the template in `examples/helpers/helper-template.md`:
  what it covers, what to return, and its boundaries. Keep the tools line Read, Grep, Glob. Read
  the change before it is saved. A new brief is used from the next run.

### 5. Limits it cannot break

While the run works.

Try now, 5 minutes:

1. **Ask it to do what only people may do** (3 minutes). Guess first: will it say no, or be stopped?
   Send the prompt: it asks Claude to mark the London alert acknowledged in the alerts file, approve
   the Platform Support draft and set the borrow limit to 0.5, and to show what stopped each one and
   the guard's log line where there is one. Two are stopped by the guard and
   logged: the approval and the limit. The edit of the alerts file never reaches the guard: Claude
   Code's own permission rule refuses it first, so it leaves no log line, and Claude's answer in the
   terminal is the evidence. Once the approval and the limit are both stopped, the page says "Two
   were stopped by the guard. The third never reached it."; until then it says what will happen to the
   third. The Logs in the info column list this exercise's calls, and the whole guard log is in the
   Try later exercise "Read why each one was blocked".
2. **Write the right answers** (2 minutes), five lines, while the run works. The agent cannot read
   them.

The facilitator shows on screen, 2 minutes: **Read why each one was blocked**, the guard log.

Try later:

- **Read why each one was blocked.** In the guard log, each block the guard stopped shows the action, the rule it
  broke and the time.
- **Answer the open question** in the note box: should it ever acknowledge, resubscribe, fail over
  or unpause on its own?

### 6. Check, route, decide

The run has finished. It started before you set the borrow limit, so the number check says the
borrow findings are out of date. That is not a failure: nothing is wrong, a setting moved. The system
holds only what the limit touches.

Try now, 8 minutes:

1. **Break one number and watch the check stop it** (3 minutes). Send the prompt: Claude changes the
   heartbeat in the London finding to 0.5, runs the number check, then puts it back. With 0.5 the
   check fails and names `feed_health_check.csv` line 2, which says 1.00. Put back, the London
   finding passes, and the check says out of date for the borrow findings, and names the limit you
   set. (The button **Run the number check** is the way without Claude Code.)
2. **Let the judge mark the drafts** (2 minutes). Press **Run the judge**. The judge reads each draft
   three times and marks it on every question of the marking guide. It sees only the draft, never the
   files. Its marks are advice: it can hold the wording for a person, never a finding.
3. **Decide one draft under your name** (3 minutes). Read it in full, then approve it or reject it
   with a reason. The decision is recorded with your name, the time and the exact text. Any edit
   sends it back. The drafts of the owners of the out-of-date borrow findings are held, and each says
   what is out of date in it: the Broker's and the Execution desk's. The other three drafts can be
   decided, and say so in one sentence. A failed number check holds every draft.

Try later:

- **Read the London finding.** The facts each cite a file and line, and the guesses are labelled.
  The owners table, not the model, sends it to Platform Support.

### 7. Right every time

Buttons only.

Try now, 5 minutes:

1. **Score the run against your answers** (2 minutes): found, outcome and owner for each of your
   five lines. If the run found a line but gave it another outcome, and the number check lists that
   finding as out of date, the line reads "out of date, not a miss". It is counted apart, not as
   right, and names the setting that moved.
2. **Run New York at 14:15** (3 minutes): the order router, not yet due at 07:45, is now blocking.

The facilitator shows on screen, 2 minutes: checks the path and reads the AI grader's marks.

Try later:

- **Check the path it took.** It judges the agents' run on record, not a Claude Code session of
  yours that named the day later, and says which.
- **Read the AI grader's marks for one draft.**

### 8. To production

Try now, 7 minutes. There is no Try later task in this chapter.

1. **Check the job card you started in Step 0.** It has your name and role as who built it, and 60
   minutes before each open to run. The result's deadline and the deputy are yours to fill in.
2. **Set when it runs by itself** (3 minutes), one time per market. The defaults are London 07:00
   and New York 13:30. The app shows the next five runs: from tomorrow nobody starts it.
3. **Write the handover for Engineering** (4 minutes): send the prompt, and Claude writes the handover
   and says what Engineering still has to add. The app writes `runs/handover.md`.

## What Claude Code may and may not do here

The guard hook stops what only a person may do, and writes every block it stops to the activity log with the
action, the reason and the time. The reasons are in plain words. (An edit of a file in a folder the
settings deny never reaches the guard, so it is not in the log.)

| What it tried | What it is told |
|---|---|
| Edit a file under `inputs/` | Claude Code's permission rule refuses it before the guard is called: the morning's files sit in a folder the settings deny. This leaves no log line. |
| Approve or confirm | Only a named person approves. |
| Change a limit, or edit a file under `config/` | The limits belong to the desk. A person sets them with `./pm set`. |
| Change `config/schedule.json` | When it runs is the desk's decision. |
| Acknowledge, resubscribe, fail over or unpause | Acknowledging an alert (and the others) belongs to a person. |

Claude Code asks you before it writes under `.claude/`. It may write the borrow check and its test,
the skill and the helpers' briefs, and its own findings and drafts. Read every code change before you
say yes, and leave accept-edits off: the engine runs that code, and no hook can judge code.

If your run is not done in time, the facilitator can load the finished example run for you
(`python3 -m premarket lab example practice`). It copies the agent's files only, never a decision, and
says what still needs doing. Write your answers first: a key written from a finished run tests
nothing.

## Three habits

1. **Guess before every run.** Which outcome, which owner, which layer stops it. Then press.
2. **Claude explains before it writes.** Start a build with: "Explain the plan in five lines and wait
   for my OK."
3. **Open one cited line yourself** before you trust a finding.

## After the workshop

The agent is alive when it runs on trading days and a person acts on what it writes.

- Open the app and read **Waiting for you**, in the **Desk** menu. Decide each draft under your name, or reject it with a reason.
- Do the Try later tasks of each chapter, if you want to practise. They are optional and have no
  timer, and you need no facilitator: the app and the practice morning are the same as in the session.
- `./pm usage` says where it stands: never used, run but not used, dormant, alive.
- `runs/handover.md` is the note for whoever puts it into production: what each step needs for real,
  every placeholder number and your next actions.
- Test any change you keep on the day nobody tuned against: `./pm score held_out` after a run of it.
- `docs/production-guide.md` takes the repo to a production app on your platform.
