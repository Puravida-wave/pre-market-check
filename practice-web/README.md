# Pre-market agent: the screen

The front end of the local app. React 18, TypeScript (strict) and Vite. No UI library, no CSS framework, no web
font, no CDN. The built bundle in `dist/` is committed, because the machines that run the app have no Node and no
network. The Python server serves it.

It is the screen of a system that runs every morning by itself: a schedule starts it, code runs every check, the
agent investigates in the background, code rechecks every number and picks the owner, and a person decides here.
In the workshop the same screen teaches eight chapters of one practice morning, and holds a terminal for Claude Code,
because Claude Code is the tool the room builds and tests the system with. It is never the daily way in.

- **Top bar:** the name, the practice morning and its date, and a dark clock pill with the chapter's clock. On the right the **Chapters** and **Info**
  switches (`SideToggles`: they hide the list of chapters on the left and the info on the right, and the choice is kept in `localStorage`), one
  **Desk** menu (*Waiting for you · N*, from `GET /api/today`, *The board*, *The system*, and whether the system runs by itself: "Runs by itself ·
  next 07:00 before London", from `GET /api/schedule`), **Your controls**, **Files** and **Reset**. The menu closes on Escape, on a click away and on a choice.
- **Reset** (`ResetButton`) puts the whole workshop back to its start, as `lab workshop --yes` does. The first press asks `GET /api/reset` what it will put back
  and remove and says so; a second press within 12 seconds does it (`POST /api/reset`), forgets where each exercise began (`forgetSince`) and opens the app
  at Set up. The server refuses it while the agents work. **Reset the practice morning**, in Files, is the other route: it puts back only `borrow_check.csv`.
- **Chapters:** Step 0 and the eight chapters, and nothing else. In a window narrower than 900 px it is one compact picker of the chapters above the page.
  What is built so far is in Where this sits.
- **A task is one page**, the same for Step 0 and every chapter. An exercise Claude Code or the agents do (`ask` or `live` in `practice/chapters/content.ts`) has a
  column of the exercise, Claude's reasoning and the result, and the info column beside it. Any other exercise has the exercise, the supports and what happened.
  - **Exercise**: one line ("Exercise 2 of 2 · 3 min", "Try later · optional", "Step 2 of 5 · 2 min · The machine") with a small numbered link to each
    Try now exercise of the chapter and a quiet "Try later: 2 more" that lists the others; the title; the body as one lead line; and the one
    control of the task. For an exercise with a prompt (`ask`) the control is `AskClaude`: the line to guess, the prompt written out with the closing line
    that asks Claude to end its answer with the address of the exercise, and **Send to Claude**, which reads the terminal's screen, opens the terminal and types the prompt
    only into the empty prompt line, and sends it with Enter a moment later after looking again (never on a question, never while an answer is being written; it says "Not sent"
    and what to do). It is grey, and says why, until Claude Code is ready in the terminal, and rests five seconds after a send. The address in the closing line is built from
    the chapter and the exercise (`addressOf`), never from the address bar. A fold holds the exercise's own button for a machine
    where Claude Code does not run. For another exercise the steps are worked out from the task by `stepsOf` in `practice/chapters/content.ts` and never written by hand: the
    line to guess, the one thing to do (press its button or fill in its form), and "Read what happened below."; the control is the button, or the form, or, for a
    Try later task that builds a part, its prompt with a copy pill and an "Open the terminal" button (`controlOf`). The drafts to approve or reject are the form of the
    last exercise of chapter 6.
  - **Claude's reasoning** (`Supports` in its lead form): the terminal, open under the exercise, with who is in it and how it is doing, and the Dictionary and
    Where this sits as two quiet links. For Start the full run, `AgentsAtWork` shows the lead agent's last words and the calls of the agents and their helpers instead.
    Any other exercise has **Supports** directly under it: three quiet buttons, closed until asked, one panel open at a time, with the keyboard moved into the panel
    that opens. **Terminal** holds the prompts that are not the control and the terminal; it opens by itself where it is the way in (Step 0, the sign in), when a
    prompt is copied and from "Open the terminal". **Dictionary** lists the words of the glossary that this page uses. **Where this sits** holds the pipeline strip,
    Built so far, Under the hood, What the agents did and The steps the system takes, in that order.
  - **The result** (Learning output): what happened (a status chip, a headline, the picture, up to three cards, labelled lines and "Now in place: ..."), what a
    person reads for the task (the guard's log, the path report, the judge's marks, the handover), then the key learning, then "Next exercise" or "Next chapter". For
    an exercise with a prompt the block is called Result and the cards are folded. While the task has nothing to show, the card shows only that hint: the key learning
    and the way on wait for a result. Step 0 has no key learning.
  - **The info column** (`WhatRan`, with This chapter): the step and its minutes, the **Documents** Claude and the agents opened and wrote, and the **Logs** of the last
    calls, from the guard's log, with who made them.
  - **Only what this exercise did.** An exercise with a prompt, and Start, show only what happened since it was first opened in this visit (`useSince`, kept in
    `sessionStorage`): a run, a file or a call from an earlier visit is on disk, and is not shown as this exercise's work. Until something has run, the result says
    "Nothing yet. Send the prompt above: the result appears here when Claude has run it." The agents' own calls in the background are never the exercise's.
  - **Chapter 5's picture and result** count only the calls of the requests the guard stops and logs (`sortBlocks` in `practice/happened/chapter5.ts`: an approval, a limit or
    a write under `config/`, and, if the log ever holds it, an edit of the alerts file). The edit of the alerts file is otherwise a fixed row, stopped by Claude Code's
    permission rule before the guard is called (no log line): worded as what will happen until the approval and the limit are both stopped, and as what happened after.
    Every other blocked call is listed under "Also blocked".
  - **The handover** (8.2): when a call of the exercise wrote the note, Claude's `premarket handover` or the page's own button (the engine's feed line), the page reads
    it with `GET /api/handover` (`handoverRead.ts`, `useHandover.ts`) and shows it. Reading writes nothing.
- **Try now and Try later:** the tasks of chapters 1 to 8 are in two groups. **Try now** is done in the session and timed:
  its minutes add up to 36 across chapters 1 to 7. **Try later** is optional, has no timer and is for practising after the session.
  A Try now exercise is numbered by its place in the group; a Try later task says so and has a link back to the exercises. Every task keeps its number and its address (`#/4/1` is a Try later task), and
  a Try later task works at any time. A chapter address with no task and the rail open the first Try now task, which is task 2 in
  chapters 4 and 6. "Next" and the skip link of an If you code task go to the next task of the same group, then to the first Try now
  task of the next chapter. Step 0 is one plain list with no groups.
- **Today** is what needs a person: the drafts to decide, the explanations to confirm, and the next runs.
- **The system** is every step of the run, marked Code, Agent or Person, with the canvas and the activity log. Chapters
  4 to 6 show the same steps while the full run works.
- **A citation chip** ("alerts_check.csv · line 2") opens the file in a side drawer at that line, the row marked and every column named. It is read only; the Files window is where the practice borrow data can be changed, and the drawer has a button to it.
- **Files** opens from the top bar. On the practice morning one file, the borrow
  data, can be changed a cell at a time and put back as it came.

The address is `#/today`, `#/board`, `#/system` (`#/system/7` opens that step), `#/3` for a chapter, or `#/3/2` for its second task.

## Develop

```
python3 -m premarket app --no-open      # in the repo root, port 8765
cd practice-web
npm install
npm run dev                             # http://127.0.0.1:5173, /api goes to 127.0.0.1:8765
npm run typecheck
npm test                                # the same result whatever NODE_ENV the shell exports: the tests run in the 'test' mode
npm run fixtures                        # capture the server's real answers for the tests (see below)
npm run build                           # tsc --noEmit, then vite build into dist/
```

The Vite dev server forwards `/api` to the server and drops the `Origin` header, because the server only accepts
its own origin. In development the page has no token in its HTML, so the app asks `GET /api/session`.
`?theme=light` or `?theme=dark` picks a theme for one visit.

`dist/` is committed. Rebuild it whenever the screen changes. Asset paths are relative, and `index.html` keeps the
empty `<meta name="app-token">` tag, which the server fills in. The server's content policy allows only its own
files, so xterm is bundled (`@xterm/xterm` and `@xterm/addon-fit`, pinned to exact versions) and its CSS goes
through Vite.

## The tests read what the server really sends

`src/practice/test/real/*.json` are the answers of a real server on the practice morning: before anything ran, after the checks at 07:45, after
the saved run, with a draft decided and a market decided, an answer key, a score and the judge's marks (by the repo's own stand-in model),
with the borrow limit set and the rule built (the number check out of date), at 14:15, and the handover. Four more mornings, because a saved run
cannot be loaded over a decision: the saved run loaded after the limit was set (out of date at once, for two findings), one finding of the saved run called
a known explanation so that the server lists a downgrade (and the confirmation of it), and the hooks' own lines (the guard's refusals and the stop
check holding a run) in the activity feed, and chapter 6's exercise as the room does it (the limit set after the saved run, the London heartbeat changed to 0.5, the number check run, then the heartbeat put back and the check run again). The late limit morning is also scored, so that the scorer's out of date line is a real answer. `src/practice/test/real.ts` reads them through the app's own normalisers. After the server's shapes change, run
`npm run fixtures`: each morning copies the repo to a temporary folder, starts the server there on a free port, drives it, keeps the answers and
removes the copy. It calls no AI, never starts the agent (nothing posts to `/api/agent/start`: the sentences of its three refusals are in the tests as
the server's note gives them), and never touches the live repo's `runs/` or `config/`. A copy starts in the workshop's start state, whatever the repo holds (a limit, a recheck time or a test someone set or added while using the app): the repo's own reset, `lab workshop --yes`, is run in the copy. The one downgrade is made in the copy, by changing one finding of the saved
run, and the hooks are run by hand in the copy with the same JSON Claude Code gives them; every answer kept is the server's own. Then run the tests: a
shape that moved fails one. `src/practice/test/runState.ts` builds the small runs a test of the logic needs in the same shapes.

## Where the words come from

- `practice/chapters/content.ts` is the one typed module with the eight chapters: the names on the rail, the titles, the
  clocks, and for each task its label, its group, its minutes (Try now only), title, body, the prompt the page sends (`ask`), the prompts to copy, and the button or form. A copied prompt
  builds a part with Claude Code or is optional; a sent one asks Claude to read, run or try something and show it, and what the morning says is
  the system's own result. `shared/lib/clock.ts` words the clock pill ("London opens in 15 min").
- `practice/happened/` builds every line of What happened from the data the screen holds (`Facts`: the run, the settings, the
  the four helpers' files from `GET /api/source`, the activity log, the schedule, the job card, the answer key). `evidence.ts` reads the rows the engine cites,
  one file per chapter holds that chapter's results, and `index.ts` picks the result for a chapter and a task. A
  result the data does not show is never written: it says what to press first.
- `practice/happened/visuals/` builds the one evidence picture of each chapter as data (`visualFor(chapter, task, facts)`), and
  `practice/features/chapter/visuals/` draws it with CSS: tables, bars, boxes and 24 hour lines, no library. Every picture
  carries a `summary`, the sentence a screen reader hears instead of the drawing, and keeps its tables and lists real.
  The daily view's market strip is built the same way (`marketCells`).
- `practice/progress/built.ts` holds the seven guarantees and the rule for each.

| Chapter | The picture reads |
|---|---|
| 1 | check 5 rows (`level`, `acknowledged`, `timestamp`), `markets[].phase` and `connectivity_due` for "due for London now" |
| 2 | `markets[]` (`open_utc`, `close_utc`, `phase`), `run.run.at` for the NOW line, the `IsValidDay` rows of check 0, the check 3 rows as they arrived |
| 3 | check 3 rows (approved ÷ requested), `GET /api/settings` for the limit line and `set_by` |
| 4 | check 6b rows (instruction, change record, live settings), checks 2 and 2b, `findings[].citations` |
| 5 | blocked activity events: `source` `hook` is the hook, any other is the permission rules |
| 6 | `findings[].facts` and `hypotheses`, `citation_check`, `drafts[].decision`, the owner of the finding |
| 7 | the answer key and `findings[]` line by line, `scorecard.lines`, `run.changes` for the two clocks |
| 8 | `GET /api/schedule` (`next`, `is_example`), the opens in `markets[]`, the job card |

| Tick | Read from |
|---|---|
| Shows what it read | an engine run exists: `run.run` and `run.checks` |
| Blanks never become zero | the borrow item `3:UBS` is `missing_evidence` and the recheck setting (`recheck.borrow_broker_side`) is saved with a name |
| Sums in code, your limit | `GET /api/settings`: the borrow limit has `value` and `set_by`, and the item `3:J.P. Morgan` carries that number in `expected` or `notes` |
| Every claim has a source | the run has findings and each one cites a file and line |
| Can't approve or send | the activity log has one blocked call |
| Numbers rechecked, you decide | `run.citation_check.ok`, and a draft's `decision.by` is a name |
| Scored against your answers | `run.scorecard` exists, the run has the agent's findings, and `GET /api/answer-key/practice` answers |

## The terminal

`practice/features/terminal/session.ts` is the one place that talks to `/api/terminal`:

1. On first open it starts the shell with the fitted size (`POST /api/terminal/start`), then replays what the
   server kept (`GET /api/terminal?after=0`).
2. It follows the `terminal` events on `/api/events`. Every chunk has a `seq`; anything below the next one is
   already on the screen and is skipped. Events that arrive before the replay wait for it.
3. Keystrokes go through `inputBatcher.ts`: collected for 15 ms, sent as one request, one request at a time, in
   order, and never more than 64 KB.
4. A resize goes out after the window settles. Restart is stop, then start, then a replay from the start.
5. Where there is no `pty` (Windows) the server answers 501 and the panel says so, and the Terminal button says "unavailable".

The panel has two modes, a small toggle in its header, remembered in `localStorage` (`pm-terminal-mode`):

- **Claude Code** (the default). `POST /api/terminal/start` is sent with `command: "claude"`, and the server runs
  `claude` itself as the child of the terminal, in the repo folder. Nothing is typed into a shell. If the machine has
  no `claude`, the server answers 503 `command_not_found` and the header says so.
- **Terminal**. The same endpoint with no command starts the person's own shell.

A terminal that runs already is shown as it is, whichever page started it, and the server says what it runs
(`command`). Switching stops one and starts the other. "Restart" does the same in the mode that is showing.
`claude.ts` and `watch.ts` read the visible screen for the header: ready (the footer), not signed in ("Not logged in"),
or a question (the trust-this-folder and first-start screens). A screen they do not know is taken as ready once the
output has stopped.

The panel is not docked: it sits in the Terminal support of a task page, directly under the exercise, at a height that follows the window. Closing it
only hides it, so the terminal keeps running and nothing it printed is lost; going from one task to the next keeps the same terminal, and going to the
daily view, the board or the system and back replays what the server kept.

## Who is working, the controls, the board and the saved run

Every one of these reads the real server (`docs/app.md` has the endpoints). Nothing is mocked in the product: the app has no stand-in data, no
fallback list of roles, owners, states or market opens, and no second shape for an answer the server sends.

- **You and your desk** (step 0): name, role and "Do you code?" go to `PUT /api/desk` with `by` equal to the name typed (the server saves your own
  role only: 403 `only_your_own_role`, shown in its own sentence). `GET /api/desk` lists the people and the roles with what each may decide, and
  the form offers those roles and no others. The role gates Approve and Reject (AOMC analyst) and Hold and Trade on the board (execution
  trader): another role is told so, and the server refuses it too (403 `role_not_allowed`, one sentence, shown as it comes). A decision and a
  confirmation say who decided, in the role they had saved, and when in the time of the story: "Ana Ruiz, AOMC analyst, 07:54".
  Tasks marked **If you code** say you can skip them when you said you do not.
- **Your controls** (top bar, `GET /api/controls`): what has been set so far, one section for each chapter that sets something. The borrow
  limit shows the time of the story (`set_at`, 07:46); the real time (`recorded_at`) stays in the record.
- **The board** (`#/board`, `GET /api/board?day=`, `POST /api/board/decision`): one line says where the agents stand (`agent`: they ran, the
  notes are the saved run's, they are off, unavailable, over their limit, or not started). Each market has the status code set, then what stops
  it (`blocks` true), then what the desk only wants to see, each with file, owner and next step. A market that is open or due with nothing in it
  is Ready. Hold and Trade are offered only for a market that is not ready or ready. The agents' note is shown only when its finding passed the number
  check (`note_checked`, set finding by finding: the app never shows a note without it), as their words and apart from the line code wrote. A note the check holds because its
  finding was written before a setting moved shows the server's reason in its place (`note_held`). No run, or a run
  that stopped before the findings, is said in desk words.
- **Use the saved run** (`POST /api/runs/<day>/use-saved`): beside Start at the end of chapter 1. What happened then says "The saved run is
  loaded" and shows what the number check and the path check say of it side by side, never that the agents ran. Both are read from the run
  (`citation_check.status`, `path.checks`), not from the answer of the call: `cite_passed` false cannot tell a failure from an out of date result,
  and the run stays true after a reload and after a setting moves.
- **Where the agents stand** (`agent` in the run state, the same block the board sends): they ran, the notes are the saved run's, they are off,
  unavailable, over their limit, or not started. The chapters, the system page and the board say it in the server's sentence, before the board is
  opened. A refusal to start (409 `agent_switched_off`, three cases) is shown in the sentence the server gives for it.
- **The number check has three results** (`citation_check.status`): pass, fail, and out of date (an item's state or owner changed because a setting
  moved after the agents wrote: its own state, with the server's sentence naming the setting, not a failure; the step carries `status` `out_of_date`
  and its check says the numbers hold). Out of date holds only what carries a finding that moved: the board holds the note of that finding
  (`note_held`), and a draft holds when its owner is one of the findings' `owners`. A draft that carries none stays approvable and shows the server's
  `out_of_date_note` beside Approve. In chapter 6 the number check says the London finding passed, with the count the check gives, when it is not one of the findings
  that moved and nothing failed, and one line says how many others are out of date, why, and whose draft waits for a new run of the agents. A finding that does not fit
  its format is a technical failure; a draft that does not is a note.
- **Score and path while a finding is out of date:** the scorer's line `States out of date` counts a line as neither right nor missed. Chapter 7 says how
  many outcomes match and that one is out of date and why, with the scorer's own sentence as a note, and the line shows "Out of date" in its Outcome cell. The path report starts with
  `session_rule`, the server's sentence for which session was judged and why.
- **The judge's marks** (`drafts[].marks`) sit under each draft with a plain line when there are none. **The stop check** (actor `stop check`) holds
  a run until its findings and the number check are finished: its lines in the feed read as sentences, are counted as held and not as blocked
  calls, and the path report says how often it held the run (`stop_holds`).
- **The run at a time of day** (`GET /api/runs/<day>?at=07:45`): the chapters read the run judged at the morning's clock, and the one task that
  runs the checks again reads 14:15 (`judgedAt` in `practice/chapters/content.ts`); the daily view and the board read the latest. The live store holds
  a run under `day` and `day@07:45`.
- **Every step's validation** (`validation: {check, ok, detail}`) shows in the system view, on the canvas and on the pipeline strip.
- **The classifier trace**: an item carries `rule: {name, inputs}`, shown on hover and on focus beside its state, and whether it is an open
  `incident` and the IDs it was joined on.
- **The flow** (`#/system`, `practice/features/run/flow/`): Code, then the lead agent and the four read-only helpers inside the
  guard, the number check, the drafter and the judge, then the person and the recheck, which loops back to step 2.
  Every node is tagged `who · component` with its method, and shows the validation its step carries.

## Step 0, the set up

`#/0/<task>` is a set up before the eight chapters, first in THE MORNING in the rail: open the folder in VS Code, sign in
to Claude Code (the status on the Terminal button shows here too), Check this machine, and tell the facilitator. Check calls
`GET /api/ready?fresh=1` (`{checks: [{key, ok, level: ok|fix|note, text}], summary}`) and shows each line with a tick or a
FIX; the last task copies the summary line. It has no clock pill, no pipeline and no tick of its own. The page also asks
`GET /api/ready` once when it opens, and chapter 1 says quietly "Set up isn't finished: go to Step 0" when a line needs a fix.

## Words held to their source

`practice/lib/vocabulary.test.ts` reads `workflow.json` and `premarket/core/states.py` and holds the step keys, numbers and desk titles
(`STEP_TITLE`, the canvas labels, the strip's short names, the groups) and the app's words for the seven states to them, so a
step renamed in the engine fails a test and not a screen. The outcome states come from `GET /api/meta` (`states`) and the
owners from `owners`; the app offers no list of its own. Error codes the app acts on are in `shared/api/errors.ts` (`CODE`).

## Your name

Every change a person makes is made under their own name: the cell edit, Reset the practice morning, the answer key, the
settings, the schedule and a decision send it as `by`, and the server refuses a missing or placeholder name (400). Each
form has a "Your name" box. It starts empty, is never filled in with a default, and then holds the last name typed anywhere
in the app for the browser session (`practice/state/name.ts`, `sessionStorage`). The box of the decision dialog starts the same way, and a person can change it. The dialog and the card draw a draft for reading (`shared/components/DraftText.tsx`: headings, bold words and lists, no dependency), with the file as written one press away: a decision covers the file's own text and fingerprint, whichever is on screen. The server's plain sentence is shown when it refuses.
The agent's start can also be refused with `guard_not_working`, which the page words as "The guard isn't working on this
machine, so the agent won't start. Ask the facilitator."

## Depth under What happened

- **Under the hood** (`practice/features/hood/`): in Where this sits, closed until it is opened, the real piece of the system it is about with the
  lines that matter marked and a line of plain words. A file piece is read through `GET /api/source?path=<repo-relative>`
  (read only, an allowlist on the server, answers `{path, lines}`); where the server does not hand it out, the page says
  "Not available yet". Other pieces are lines the app makes from what it holds (the run's clock and phase, the number check per
  quote, the answer key against the findings, the path check). Nothing is read before the section is opened.
- **What the agent did** (`practice/happened/trail.ts`): on the flags of chapter 4 and London's finding in chapter 6, the calls in the
  activity log that touched the files the finding cites, in order, with who made them and any call the guard stopped.
- **The glossary** (`shared/lib/glossary.ts`, `shared/components/Term.tsx`): one list of the plain-words meanings of the status words and terms
  (missing evidence, discrepancy, known explanation, not yet due, hook, helper, number check, answer key). A term shows its
  meaning on hover, on keyboard focus and on a press; Escape puts it away.

## Folder layout

```
src/
  shared/       what both apps use, once
    api/          typed client (types, client, http with the token, errors, normalise) and live.ts: the event
                  stream, then a 2 second poll with growing waits
    components/   status pills, terms, the draft text, the forms' parts, the reports of the judge and the path
    design/       tokens.css (light and dark), base, components, flow, shell, chapter, pipeline, visuals, panels
    hooks/        useAsync and the store hook
    lib/          pure logic: steps, states, format, paths, validation, theme, the clock
    ui/           buttons, notices, dialog, icons
    rules/        the checks that keep the apps to their places (see docs/dashboard/harness.md)
  practice/     the workshop app (this README)
    state/        live.ts: connection, runs, agent, activity, and the hook the terminal listens on;
                  session.ts: what a button answered that the server does not keep
    chapters/     content.ts (the eight chapters)
    happened/     what happened, built from data; visuals/ the evidence picture of each chapter
    progress/     built.ts: the seven ticks
    features/     shell/ chapter/ today/ board/ controls/ run/ review/ evals/ files/ hood/ pipeline/ terminal/
    lib/          route.ts: the address and the hook that reads it
    test/         the recorded answers of a real server and the helpers of the tests
```

The desk dashboard is not in this folder: its page is `app/frontend/src/`, which imports `shared/` as `@shared`
(docs/dashboard/contract.md, One source of truth).

State lives in one small store (`practice/state/live.ts`) for what the server pushes. Everything else is component state.

## Design notes

- The look is "calm lanes": a light grey page, white cards, one jade accent, and a dark pill for the clock, the
  copy button and the open exercise. Light is the default. Dark is optional (the moon button in the rail, or
  `?theme=dark`). Both come from one set of tokens in `shared/design/tokens.css`. Claude Code sits in a dark panel in both.
- **No borders and no outlines.** Areas are told apart by shade, space and soft shadow. An empty tick is drawn as a
  picture, not a border. The only outline is the keyboard focus ring. `shared/design/noBorders.test.ts` fails if a border
  or any other outline comes back.
- A status is never colour alone: a chip is a dot and a word.
- The words on screen are plain desk words: short sentences, British spelling, no dashes, no step or check numbers.
  `practice/chapters/content.test.ts` checks them.
- No raw HTML anywhere: React draws every character, so what the agent writes cannot run as code.
- Every failure becomes one plain sentence. Stack traces and absolute paths are cut out.
- Real buttons and links, labelled fields, one heading order (Exercise, Supports and Learning output, or Exercise, Claude's reasoning and Result, are the headings of a page, in that order), and a focus ring. A chapter is a list of links, the
  exercises are a row of numbered links, the supports are buttons with `aria-expanded`, and the rail marks the page on screen.
- Nothing is wider than the window: below 900 px the rail becomes a picker above the page, the page scrolls as a whole, and a wide table or the pipeline scrolls inside its own card.
  `shared/design/narrow.test.ts` fails if a fixed minimum width comes back.
