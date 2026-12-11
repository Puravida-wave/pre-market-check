# Engine reference, by step

Code computes, the agent investigates, a person approves. `workflow.json` names the 16 steps, in three phases;
`python3 -m premarket steps` prints them. Phase 1, steps 1 to 6, is code and no AI. Phase 2, steps 7 to 12: the agent investigates and drafts
(7 to 10), code finds every number again in its source (11) and the judges mark how the drafts read (12). Phase 3, steps 13 to 16: a person
approves the words (13) and decides hold or trade (14), code rechecks (15) and code keeps what was decided (16). Steps 1 to 6, 11, 15 and 16
are code (this file). Steps 7 to 10 and 12 are the agent. Steps 13 and 14 are a person. If the agent is down, phase 1 still runs and the board
still fills: its items are marked not looked into yet.
Python standard library only (3.9 or later). Run from the repo root. `inputs/<scenario>/` is read, `runs/<scenario>/` is written.

## Steps 1 to 6: `python3 -m premarket run <scenario>`

It prints one line per step, then the sheet. `--until N` (1 to 6) stops after step N and prints only those lines.
`--phase auto|pre-open|post-open` sets the phase (below). Any command that rebuilds the evidence needs the same `--phase` as the run.
`--at HH:MM` judges every market at that time of day (UTC), on the trading date (below). `run` and `recheck` take it, and so does
the environment: `PREMARKET_AT=13:30` is the `--at` that was not given (the scheduler sets it for the agent's own `run` and `recheck`
on a day that pins its clock). `cite` and `score` rebuild the sheet at the time the run on record was given, so they never move it.

| Step | Function (`premarket/pipeline/steps.py`) | What it does | Line it prints |
|---|---|---|---|
| 1 trigger | `trigger` | Fixes the phase, the clock and the trading date, loads the config and the routing table. | `auto-phase run for worst_case, trading date 2026-11-04` (`, every market judged at 07:45 UTC` when there is a clock) |
| 2 context | `context` | Builds the market table. | `6 markets: 4 pre-open, 2 in session; 1 not due for connections yet` |
| 3 load | `load` | Reads every CSV (rows, sha256). Ids stay text. An empty cell is None, never zero. | `22 files, 126 rows, identifiers kept as text` |
| 4 checks | `checks` | Runs the 18 checks. | `18 checks ran in code` |
| 5 classify | `classify` | Totals the states the classifier gave and builds the evidence sheet. | `105 items: 49 completed, 25 discrepancy, ...` |
| 6 findings | `findings` | Counts the flags, works out the IDs each item is about, proposes candidate threads and lists the IDs with no mapping. Each market's status is then set by code from the desk's blocking list (`config/blocking.json`, read by `premarket/review/board.py`), never by the AI. | `42 flags with file and line, 9 candidate threads -> runs/worst_case/evidence.md` |

Files: `run.json` is always written. `evidence.json` and `evidence.md` are written when N is 5 or more (the threads are added at step 6).
`run.json` has `run_id` (`<scenario>-<UTC yyyymmddThhmmssZ>`), `scenario`, `phase`, `at` (the `--at` of the run, or null), `clock_utc` (the time of day every market was judged at, however it was given), `rules_version` and `settings_fingerprint` (see step 5), `started_at`, `finished_at`, `steps`,
`inputs` (`{file, rows, sha256}`, first 12 hex) and `totals`. `runs/last.json` is `{scenario, run_id}`. Before a new run, the previous
`run.json` and `evidence.json` move to `runs/<scenario>/history/<old run_id>/`. Earlier runs are never overwritten.

### Step 2: the market table

- `trading_date` is in `context/run_context.json`; the fallback is the latest `TradingDate` in `trading_hours.csv`.
- Each market (MIC) is judged at its own capture time (`premarket_sample_sources.csv`), unless the run has a clock: `clock_utc`
  in `context/run_context.json` (the practice morning has `"07:45"`) or `--at HH:MM`, which wins. Then every market is judged at
  that time of day on the trading date, the capture rows are not used, and `evidence.json` has `clock_utc`. At 07:45 London and
  Xetra are `pre_open` and due (15 minutes to the open), New York is `pre_open` and not yet due (405 minutes), and Tokyo is
  `post_close`. Only `trading_hours` rows whose `Env` equals `run_context` `environment` (default `PROD`) are used.
- Per market: `phase` (`holiday`, `pre_open`, `in_session`, `post_close`, `unknown`), `minutes_to_open` (negative once open) and
  `connectivity_due` (captured at or after open minus `connectivity.expected_lead_minutes`).
- `--phase pre-open` makes every trading market `pre_open`. `--phase post-open` makes every trading market `in_session`, so checks 14
  and 16 report `missing_evidence`. Shut markets stay `holiday`. Forced markets show `phase_forced: true`.
- It fails closed. Two rows for one market on the trading date, or a capture dated neither the session day nor the day before,
  stop the table: `market_error` says why and the checks that need markets report `technical_failure`.

### Step 4: the checks

One file per check in `premarket/checks/`. Item ids are `<check id>:<key>`. Thresholds are in `config/thresholds.json` (placeholders).

| Id | Name | Rule in one line |
|---|---|---|
| 0 | Trading hours and applicability | Open before close on a valid day; an exchange named elsewhere with no session row is `missing_evidence`. |
| 1 | Close prices | QTG vs Bloomberg and Reuters within `tolerance_bps`; sentinels are missing; close date is the previous valid session (a skipped holiday is `known_explanation`). |
| 2 | Positions | Bookings, epsilon and extractor agree; a break matched by a manual trade with a CA reference is `known_explanation` only if extractor minus epsilon is within tolerance too. |
| 2b | Suggested manual trades | A trade with a CA reference that matches a break is explained; one without a reference on an unexplained break is `discrepancy`. |
| 3 | Borrow | Empty approval is `missing_evidence`, never zero; a negative amount is `missing_evidence`; requested but zero approved is `discrepancy`; approved over requested below `min_approval_ratio` is `discrepancy` (the rule of chapter 3, which ships finished: with the rule taken out by `lab unbuild 3` it reads `completed`, with a note that the limit is not compared yet). The limit is empty until the desk sets it with `premarket set`, and with no limit a partial approval has no verdict: `missing_evidence`, "No limit set, no verdict." A request approved in full needs no limit, because no limit can be above 1. A limit that is not a number stops the check with one error in desk words. The source names the limit (`config/thresholds.json borrow.min_approval_ratio (Not set yet)`), never the procedure step. |
| 4 | Order books | Only where `run_context` requires it; flagged products above zero is `discrepancy`. |
| 5 | Admiral alerts | Red and unacknowledged is `discrepancy`; acknowledged red or unacknowledged non-red goes to review; an unknown level is `missing_evidence`. An alert about an engine (its name is in `iota_engines.csv`) or about a market's feed (`XLON_MD_Primary`) waits for the market as check 10 does: `not_yet_due` while every market it serves is waiting for its connections to become due (the US engine's alert at 07:45), `discrepancy` once one is. An alert about a market's feed takes the `feed_connectivity` route (Platform Support). A red alert about a live engine is an open incident: it takes the engine's route (`market_access`, ATI), carries `incident: true` and is told to its owner at once, whatever state it is in for blocking. Any other alert has no market. |
| 6 | Risk settings | Rejected change present, self-approval or no approver is `discrepancy`. |
| 6b | Risk instructions | An instruction effective today needs an approved, entered change; entered changes need an instruction; a Rejected instruction whose change was entered is `discrepancy`. Text is not parsed. Every item goes by the `risk_instruction` route: the Execution desk, so an instruction that never went live is the desk's. |
| 7 | Tyburn health | Tick age at capture within `max_age_seconds`; no row is `discrepancy` once connectivity is due, else `not_yet_due`. |
| 8 | Tyburn signals and features | A change landing after session start is `discrepancy`; every item goes to review. |
| 9 | Alpha strength | Change since previous within `max_abs_change`; never blocking. |
| 10 | Iota and market access | A live engine with a service down is an open incident (`incident: true`, its owner is told now) and a `discrepancy` and `blocking` once one of its markets is due for connections, and `not_yet_due` while every market it trades still waits for its connections to become due (the note says when New York opens and to check again before). So is an exchange that no live engine lists, `discrepancy`. At 07:45 ENG-003 is `not_yet_due`, owned by ATI from the first minute and counted against New York, never London; at 14:15 it is a blocking `discrepancy` for ATI. There is no 14:00 recheck as the first contact. |
| 11 | Feed health | Zero heartbeat is `discrepancy` once due, else `not_yet_due`; below `degraded_below` is `discrepancy`; a trading market with no feed row is `missing_evidence` once due. |
| 12 | Desires and forecasts | PROD rows in the TTO regions against the limits in the file; an empty cell never hides a breach. |
| 13 | Alpha status | Status in `ok_statuses` is fine; unreadable status or empty strength is `missing_evidence`; otherwise `discrepancy`. |
| 14 | Post-open optimiser | Guidance only: `not_yet_due` before the open, `missing_evidence` after. |
| 16 | T0 desired trades | Guidance only: same. |

A check that throws or returns `None` becomes `technical_failure`. A missing file, or files with no
rows (unless the module sets `EMPTY_OK = True`), becomes `missing_evidence` (`<check>:input`). An empty required cell gives that row a
`missing_evidence` item. None of these stops the other checks.

### Step 5: the seven states, and the one ordered classifier

`completed`, `discrepancy`, `known_explanation`, `not_yet_due`, `not_applicable`, `missing_evidence`, `technical_failure`. A check never picks a state. It reports what it found about one item as `Facts` (`premarket/core/states.py`): whether the day's rules cover it (`applies`), whether it is due yet (`due`), what is missing, what the rows show to be wrong (`breaches`), the recorded reason that explains it (`explained_by`), and the values it read. `classify` applies one ordered list of rules, and the first rule that matches decides:

1. `not_applicable`: the day's rules do not cover the item.
2. `not_yet_due`: it is not yet time to judge it, so a wait is never a failure.
3. `missing_evidence`: something the rule needs is empty or unknown, and nothing read is already wrong (an empty cell never hides a breach).
4. `technical_failure`: the check could not finish.
5. `completed`: nothing read is wrong and nothing needs explaining.
6. `known_explanation`: a recorded reason accounts for every difference.
7. `discrepancy`: the catch-all, for a person.

Every item carries `rule: {name, inputs}` (the rule that fired and what it read, plus the values the check read, such as `{"ratio": 0.8, "limit": 0.85}`), `rules_version` (the version of this table, `RULES_VERSION`) and `settings_fingerprint` (twelve characters of a hash of the values in `config/thresholds.json`, not of who set them), so two runs with one fingerprint were judged by the same limits. The evidence sheet and `run.json` carry the same version and fingerprint. `tests/unit/core/test_classify.py` fails when two rules can match the same case unless the overlap is listed as intended, and when the table changes without a new version. A check takes the worst item state (`technical_failure` > `discrepancy` > `missing_evidence` > `not_yet_due` > `known_explanation` > `completed` > `not_applicable`).

Item: `item_id, check_id, state, rule, scope {type, value, region}, observed, expected, expected_source, evidence [{file, line, fields}], notes, blocking, needs_agent_review, route_hint, owner, recheck_minutes, minutes_to_open, incident, rules_version, settings_fingerprint`, and, after step 6, `ids` (the IDs it is about: stock, market, engine, instruction, broker, alpha, region). Evidence lines are the lines an editor shows (header is line 1).
`owner` and `recheck_minutes` are looked up from `route_hint` in `config/routing.json` (no hint uses `default`). The model never chooses an owner: the cite check refuses any owner the table does not give (rule 5).
Top level of `evidence.json`: `scenario, trading_date, generated_at, config_file, markets, checks, totals, threads, missing_mappings, warnings, market_error, phase, clock_utc, rules_version, settings_fingerprint`.

### Step 6 and step 9: candidate threads, joined on IDs

`premarket/pipeline/correlate.py`, driven by `config/dictionary.json`. The dictionary lists every column of the 22 sample files with its type, unit, allowed values and the IDs that link it to other files: a stock (its RIC, or its account number: `dpfmId` in the positions and trades, `objectId` in the risk files), a market (`venue`, `exchange_ids`, `ExchangeCode`, or the start of an alert name), an engine (`engine_id`, or an alert named for it), an instruction (its Jira ticket), a broker (its bank name, or its clearing code through the crosswalk UBS=UBSS, J.P. Morgan=JPMS, Goldman Sachs=GSCO, Morgan Stanley=MSCO, with Barclays flagged as having no code), an alpha and a region. An item gets the IDs of the rows it cites, read through the dictionary and nothing else: no free text is parsed.

Considered: items in `discrepancy`, `missing_evidence` or `technical_failure`, items with `needs_agent_review`, and open incidents. Two items are linked when `config/dependencies.json` has an edge between their checks (either direction) and they share that edge's ID. A thread is a connected group of at least two items: `{thread_id, key, join, item_ids, checks, edges_used, sources}`, largest first, and `sources` lists for each member the rows it cites, so each keeps its own. On the practice day the AAPL restriction (RI-000782), the position break and the suggested buy MT-0004514 come out in one thread on `stock` `00034567`. The agent decides which threads are real.

A join never multiplies rows. A key that two rows claim (a bank with two borrow rows, an engine with two rows, a RIC tied to two account numbers) is not joined on, and becomes a missing mapping in `missing_evidence`: "borrow_check.csv has 2 rows for the bank UBS (lines 5 and 7), so nothing is joined on it. Fix the file, then run again." An ID on a cited row that nothing maps is a missing mapping too (a market with no session, a clearing code the crosswalk does not list, Barclays with no code). They are listed in `missing_mappings` in `evidence.json` as `{kind, id, state, text, evidence}`.

## Steps 7 to 10: the agent writes `findings.json` and the drafts

Step 7 is the lead agent (the Chief) reading its rules, its skill, its permissions, the last run and memory. Step 8 is the helpers investigating what code flagged. Step 9 links the findings, starting from the candidate threads of step 6. Step 10 drafts one message per owner. The shape of `findings.json`:

```
{"scenario": "worst_case",
 "findings": [{"finding_id", "title", "check", "state", "item_ids": ["3:Nomura"], "owner", "recheck", "explanation",
               "citations": [{"file": "borrow_check.csv", "line": 7, "field": "BorrowUtilisationStats.ApprovedBorrowDollars", "value": "0"},
                             {"file": "context/handover.md", "line": 25, "quote": "Nothing heard from Nomura"}]}],
 "reviewed": [{"item_id": "6b:RI-000784", "verdict": "mismatch", "citations": [...]}]}
```

## Step 11: `python3 -m premarket cite <scenario>` (writes `citation_check.json`)

Rebuilds the evidence from `inputs/` every time. Exit 0 clean, 1 on problems, 2 if findings are absent.
1. Every finding and reviewed entry has a citation and each resolves. A CSV is cited by `field` and `value` (a `quote` never replaces the cell). A `context/` file is cited by `quote` (12 characters or more) on that line.
2. `state` is one of the seven.
3. A finding may cover items in different states. For items the engine marked `discrepancy`, `missing_evidence` or `technical_failure`, its `state` must be the most severe
   of its items' states, or `known_explanation` with an explanation, two distinct citations, and one that is a row of that item's own engine evidence (judged per item).
   Every downgrade is listed under `explained_by_agent` for a person to review.
4. Every such item, and every item flagged `needs_agent_review`, is covered. Items in the three states need a finding; `reviewed` covers only flagged ones.
5. `owner` is the owner `config/routing.json` gives. If the engine gave any of the finding's items a route, that route's owner stands. If it gave none, the owner is the default one on the items, unless the finding names a route key in `route`: then the owner must be that route's, and the choice is listed under `routed_by_agent` for a person to review. `recheck` is not empty unless the state is `completed`.
6. Every finding has a `finding_id` of its own. An id used twice is a failure, also when the two differ only in case, spacing or a letter that reads the same (`F-10` and `f-10`), and so is one that reads like a name the check makes up for an entry with none (`finding #3`, `reviewed <item>`).
7. Every draft is named for its owner: `<owner>.md`, with the owner written exactly as `config/routing.json` writes it. `Broker desk.md`, `broker.md` and a name with a letter that only looks like the right one are failures.

The number rule reads every figure, in backticks too (`premarket/core/numbers.py`). It skips only a file reference (`borrow_check.csv:4`), a list number or a "check 3", "step 3", "line 3" or "rule 3" of two digits at most, and the digits inside a name (`ENG-003`, `F-10`, `7203.T`). A number with thousands separators, a decimal point, a percent sign or a currency sign is a figure wherever it stands.

`findings.json` and each draft are read once. What was read is what is checked and what is fingerprinted, so text written while the check runs is never covered by it.

If a person moved a setting after the agents wrote and nothing is wrong, `status` is `out_of_date` (exit 1), not `fail`. The fingerprint in `findings.json` is believed only when the engine was judging the day under those settings when the file was last written (the engine keeps when it began under each set of settings, in `runs/<day>/evidence/settings/`, which the agents cannot write), or when the file is the saved run's own bytes. Findings written after the engine ran under the new setting, with the older fingerprint on them, are held to the day as it is, so a failure cannot be called out of date. `out_of_date` holds the `sentence`, the `settings` that moved in desk words ("the borrow limit was not set and is now 0.85"), the `findings` that are out of date and `new_items`, the items the checks now flag that no finding covers. Each finding there is `{finding_id, written_for, item_ids, owners, cited_by, rows, figures, values, problems}`, and `new_item_links` gives `{owners, cited_by, rows, figures, values}` for each new item. `owners` is the owner the finding was written for and the engine's own owner, now and before, of every item the setting moved; `rows` are the file lines the engine's evidence for those items rests on; `figures` are the numbers in those rows; `values` are the names of the items (the bank, the security, the alert); `cited_by` is the owners of the other findings that cite one of those rows.

## Step 12: `python3 -m premarket judge <scenario>` (a person runs it; the Chief never does)

The judges ask one yes or no question each of every draft (the rubric is `evals/rubric.json`) and write `runs/<scenario>/judge.json` and `judge.md`. The marks are advice. The judges never grade numbers, states or owners, and no status in a run follows a mark. The step is done only when the judge ran and left `judge.json`: a run with no judge shows it as not done, and a `judge.json` that is there and cannot be read shows as failed, never as not run. A draft changed after the judge marked it is said in the step's validation. `judge` takes its own words and settings (`config/judge.json`, `.claude/agents/judge.md`).

## Step 13: `python3 -m premarket approve <scenario> <draft file> --by <name> [--reject] [--note text]`

A person records a decision on `runs/<scenario>/drafts/<draft file>`. It appends `{draft, sha256, decision, by, role, at, note}` to `approvals.json`, with `story_at` when the story has a time, and with `out_of_date` (`{settings, items}`) when it is an approval made while the number check said other findings were out of date, and says nothing was sent. This kit cannot send. Exit 2 if the draft is missing. An approval is recorded only for the text the number check read: if the draft is not those bytes any more, nothing is recorded (exit 1).

An approval waits for the gate (`premarket/review/gate.py`); a rejection never waits. The gate asks that the number check passed on the findings, this draft, `inputs/` and `config/` as they are now, and that a person confirmed every problem the agent explained away. When the check says out of date, a draft is held if it carries something out of date. The agents write the findings and the drafts, so the gate goes by what they cannot shape, the engine's evidence and the exact name of the draft's file:
- the draft's owner (`drafts/Broker.md` is the Broker's) is among the `owners` of an out-of-date finding or a new item, or among its `cited_by`;
- its text names the finding, one of its items or one of its `values` ("J.P. Morgan", however it is spaced or cased);
- it cites one of its `rows` (`borrow_check.csv:4`), or quotes one of its `figures` (61,200,000).

A held draft says so in one short sentence: "This draft is out of date: F-10 and F-10G were written before a setting moved (the borrow limit was not set and is now 0.85) and their items are or were Execution desk's. Run the agents again." `gate.out_of_date_detail` gives the long form, one sentence for each thing the draft carries. The other drafts can be decided, and the sentence beside them says what code checked and that it did not judge the words. Whenever that cannot be shown for every draft, every draft is held, with the reason: the check does not say whose something is, the owner an out-of-date finding was written for has no draft, the owners of something out of date have no draft, a draft is not named exactly for an owner in the routing table, or a draft holds letters that only look like plain ones. A failed check holds every draft, and so does a finding, a draft, an input or a setting changed after the check, whatever is out of date.

One decision reads the check once and the draft once. The gate's answer, the names it looks for and the digest on the record are all of those bytes, and in the app the digest of the text the person was shown must be the same.

## Step 14: hold or trade, in the app (`POST /api/board/decision`, written to `runs/<scenario>/board_decisions.json`)

A person whose saved role may decide hold or trade (`decide_hold_or_trade` in `config/desk.json`: the execution trader, the workflow's execution lead) decides hold or trade for each market that is due on the 07:55 board: `not_ready` or `ready_with_exceptions`. A market that is closed or not due yet has nothing to decide. Each record is `{market, decision, by, role, at, recorded_at}`. The step is done when every due market has a decision by a named person, and it waits for a person once the agents' notes are on the board, or will not come. It is not an approval of the words: the two are decided apart, each by a role that may (`approve_drafts` or `decide_hold_or_trade`), in either order.

## Step 15: `python3 -m premarket recheck <scenario>`

Brings the run up to date (runs again if an input, the phase or `--at` changed since the run on record, keeping the old run in `history/`), then writes `changes.md`:
Resolved, New, Changed state, Unchanged open items, between the run before and this one. With two scenarios, `recheck <a> <b>` compares them and writes `runs/<b>/changes_since_<a>.md`. `recheck practice --at 14:15` after the 07:45 run lists `10:ENG-003` going from `not_yet_due` to `discrepancy`.

## Step 16: remember (`premarket/days/remembered.py` reads; a person files)

What the desk decided is kept for later, by a person's hand: each decision on a draft or a market is filed as a labelled case in `feedback/<scenario>/`, which the agents never read, and an open issue a person approves goes to `memory/<scenario>.json`, which the agents read the next morning and never write. No command files them yet: `/extend-agent lesson` helps a person do it. The step's status reads the two places and writes nothing. A file that says `"example": true` is one the workshop ships to show its shape, so it is not counted, and a record that is there and cannot be read is `failed`, never "nothing kept".

## The other commands

| Command | What it does |
|---|---|
| `steps` | The 16 steps from `workflow.json`. |
| `checks` | The registry: id, name, SOP step, stream, files. |
| `score <scenario>` | Compares with `evals/golden/<scenario>.engine.json` (and `.agent.json` if findings exist). Agent misses are neutral lines, never names. A key line whose finding is found with another state, while the day's number check lists that finding as out of date, is `out of date, not a miss`: it has its own line on the scorecard (`States out of date`), is not counted as right, and the note gives the check's words for the setting that moved. That holds only while the check was made on the findings being scored; with no number check, or one made on other findings, the line is `state differs`. Always exit 0. An engine key states the `settings` it is scored with (the borrow limit), and `score` puts them in a temporary copy of `config/`, so a key is scored the same whatever limit the desk has set; it writes only the scorecard. A key may also hold the `unbuilt` answers (the approval-ratio rule taken out with `lab unbuild 3`): the engine must match one whole set, and the scorecard says when it was the unbuilt one. |
| `clocks <scenario>` | Is each market's session on its own clock, and does every time in the day's files say its time zone? Only reads. Described in the next section. |
| `naive <scenario>` | The one-script alert check from the desk's notebook: keeps the alerts whose level is `Error` and whose acknowledged cell is `False`, and prints `No unacknowledged errors. London is ready.` or the matching rows. It never says what it read, so on the practice morning it says ready while three alerts are open. Exit 0 when nothing matched, 1 when something did. The agent may run it. |
| `set <key> <value> --by <name> [--why <text>]` | A person sets a limit the desk owns: `borrow.min_approval_ratio` (a number above 0 and up to 1, or `none` to unset; `config/thresholds.json`) or `recheck.<route>` (whole minutes, 1 to 120; `config/routing.json`). It writes who set it, when (UTC) and why into the file's `_source` line (`Set by Ana Silva at 2026-11-04T07:46:10Z. Why: ...`), and the time of the story beside it (`_story_at`, from `config/story.json`: 07:46 for the borrow limit). `NAME` and `Your name` are refused. A person's command: the guard hook blocks it for the agent. `premarket/core/settings.py` holds the rules, and the app's `GET` and `PUT /api/settings` use the same code. |
| `history sync \| verify \| seal [--root <repo>]` | The history database: `python3 -m premarket history sync`, `verify` or `seal` (`premarket/ledger/history.py`, tables in `premarket/ledger/schema.sql`, where each record comes from in `premarket/ledger/sources.py`). It is not the same place as `runs/<day>/history/`, where a re-run keeps the run before it. The history is `history/history.db` (the folder is set in `config/history.json`), one table that only takes new rows: the database refuses UPDATE and DELETE, and each row holds the sha256 of the row before it, worked out by the code from the row's canonical JSON. `sync` adds the records of `runs/` (the accepted skill versions through the reader of `premarket/launch/skill_versions.py`), the approved issues of `memory/`, a receipt of each notes file of `feedback/notes/` (the file, how many notes it holds and its sha256, and nothing a note says: the history folder is walled off from the agent like `feedback/`, and the text stays out until a person turns on `KEEP_FEEDBACK_TEXT` and rewrites the receipt-only tests of `tests/unit/ledger/test_history_feedback.py`) and the limits' `_source` lines that it does not hold yet, as they are now; run again it adds nothing, and two at once add each record once. A record a re-run rewrote and changed is added again as a new row whose `replaces` is the row it stands in for. The log files are never replaced, so a reset of the workshop's state makes no false rewrite. The history never becomes a second copy of the desk's data (in real use the inputs hold every trade): it keeps who, what, when and where (the file and the line) and the sha256 of what a check used, and never a value of the client's files or text that may quote one. A file read keeps its receipt (name, row count, sha256 of the whole file). An item's id is `<check>:<the key cell as the file has it>` (a bank, an alert, a security), so the history never keeps it: it keeps the item as its check and the sha256 of the whole id (`3:<64 hex>`; an id that does not start with a check's id, one or two digits and perhaps a letter such as `3`, `2b` or `10`, and a colon is kept as the sha256 alone), in the flag's `item_id`, its key and its source, in a decision's subject and record, in the items an approval says were out of date, and in an open issue's `item_ids`, so the same item is the same text in all of them and a person who has the id proves it by hashing it. The engine's own files (`runs/`, `evidence.json`, the decisions) are not changed: they keep the id. A flag keeps its item (so), check, state, owner, the limit used and where it comes from, and the file and line it cites with the sha256 of each cited row, taken from the row's text exactly as the file has it (for a one-line row, `sed -n <line>p <file> | tr -d '\r\n' | shasum -a 256` gives the same hash); it never keeps what the check observed. A fingerprint is taken only from the input file the run read (the file's sha256 starts with the run's receipt); otherwise the cite says `"sha256": null` and `why_not` (`no_receipt`, `file_missing`, `file_unreadable`, `file_changed` or `no_such_line`), and a fingerprint once taken is kept when the input is replaced later. A draft keeps its name, owner, sha256 and length, never its text. What the agent asked for is its own words: in the guard's log (`runs/.activity.jsonl`) the path of a call (`path`, and `resolved`, where a write lands) is kept only when it names a file or a folder the project has (every name in it is there, it stays inside the project and it is not an absolute path), and the helper it named (`subagent_type`, `agent`, `agent_type`) only when it is one of the four (`HELPERS` in `premarket/agent/run.py`); otherwise each is kept as `<field>_sha256`. Every other free text (a person's note, a reason, a log line, a step's summary or pattern, an issue's text, the `why` of a limit) is kept only as `<field>_sha256`. The rows of the nine tables this changed carry `"shape": 2`; a row written before it is never touched and may still hold values, and the first `sync` after the change adds each of those records again in the new shape, as a new row that replaces the old one. What was written before stays: the history only takes new rows, so a row written before the item or the agent's words were kept as fingerprints still holds the item's id (a flag's `item_id`, its key and its source, a decision's subject and record, an open issue's `item_ids`) or the path or helper the agent asked for, as it was, and nothing moves it or rewrites it (there is no migration). A record whose key is the same as before (a decision, an open issue, a line of a log) is added again without the value at the next `sync`, as a new row that replaces the older one, and the older row stays. A flag's key was the item's id and is its fingerprint now, so no row replaces an older flag: the item's flag is a new record, which keeps the fingerprints of the cited rows the older one took. A history that must not hold such a value at all is a new history. `verify`, `seal`, the counts and `GET /api/history` read both shapes, and the page never says an item: a flag's source is its file (`runs/<day>/evidence.json`), whichever row it is. Exit 0 when done, 1 when a file could not be read (it is said, never read as empty), 2 when the history could not be opened. `verify` walks the chain, the tables and triggers, and every sealed file against the live rows, and prints `History intact: N rows.` (exit 0) or the first row where it breaks (exit 1). `seal` writes the rows since the last seal to `<folder>/sealed/<first>-<last>.jsonl`, never over an old file, with the chain's hash on its last line; a history that does not verify is not sealed. `run`, `recheck`, `approve`, `confirm`, `set` and `skill accept` (not `skill versions`, which only looks) call `sync` when they finish, and so does every scheduled job (`schedule now` and `schedule start`) when its steps end, whatever the outcome (a failure is a line on stderr and never changes the exit code or the job's outcome). `history.sync_safely(root)` is the one function they all use: it never raises and gives the outcome with the sentences to say. A person's command: the guard hook blocks it for the agent. |

Options cannot be abbreviated.

## The market clocks: `python3 -m premarket clocks <scenario>`

Is each market's session on its own clock? It reads `inputs/<scenario>/trading_hours.csv`, every other CSV at the top of that day's folder, and `config/markets.json` (each market's time zone and local hours, which the desk confirms). It only reads. It writes no file, moves no state, and makes no model call and no network call. It is a report, not one of the checks.

- Each session is compared with the market's local hours on the row's own `TradingDate`. The time zone database turns them into UTC, so a change to or from summer time is followed. The comparison is exact: a gap of 30 seconds differs. A line gives the gap in minutes.
- Each market comes out as `matches`, `differs` or `not_checked`. A blank cell, a missing column, a time that does not end in `Z` or an offset such as `+01:00` (a date alone, for example), a market that is not in `config/markets.json` and a time zone the machine does not know are all `not_checked`, never a match. Such a time is never taken as UTC. Each line names the file and line it judged, and a time with no zone names its column and value. On Windows the time zone names need `pip install tzdata`.
- Every cell in those CSVs that is a date and a time with no `Z` and no offset is listed, with its file, line and column (the first 50, and the total). It is never taken as UTC.
- Exit 0 when every session matches and every time says its zone. Exit 1 when anything differs, is not checked or has no zone. Exit 2 for a day that is not there.

## The workshop's start state, and adoption

`workshop/workshop.json` says where the files of the workshop are. `workshop/start/` mirrors the repo (`workshop/start/config/thresholds.json` is
the start version of `config/thresholds.json`) and holds what the room starts from: the empty borrow limit, the borrow route in the routing table, an empty job card
(the app's Step 0 fills in who built it and its role), and the Chief's files (`CLAUDE.md`, the skill, the hook and the settings).
`workshop/finished/chapter-3/` holds the finished files of chapter 3 (the approval-ratio rule in `check_03_borrow.py`, and its test, `tests/test_borrow_rule.py`) and
`workshop/finished/chapter-4/` the finished brief of the `prices-positions` helper. The start state has both (`in_the_start_state` in `workshop.json`), so every person's checks give the same answers and the full run can start at the end of the first chapter.
`workshop/unbuilt/chapter-3/` holds the borrow check without the rule, for whoever builds the rule by hand (`unbuilt` in `workshop.json`). Chapter 4 has no unbuilt version.
`premarket/launch/lab.py` reads it and puts the files in place, and runs the guard hook and the engine in child processes from the repo root, so it is the code in the folder that runs.

| Command | What it does |
|---|---|
| `lab workshop [--yes]` | Puts the repo in the state the workshop starts from, and prints each file with `copied` or `already in place`, so a second run changes nothing. A file that is somebody's own work (it differs from every version the workshop ships) is not replaced without `--yes`. With `--yes` it is the reset between two groups: it also removes what a group leaves behind (everything in `runs/`, the practice answer key, `config/schedule.json`, `config/people.json`), puts `memory/` and `feedback/` back to the examples that ship and puts `inputs/practice/borrow_check.csv` back as the client sent it. Facilitator only. |
| `lab solve <chapter>` | Copies the finished files of chapter 3 (the rule and its test) or chapter 4 (the helper's brief) into place and prints each path. A file that differs from every version the workshop ships is the participant's own work: nothing is copied without `--yes`. Facilitator only. |
| `lab unbuild <chapter>` | Takes the finished files of chapter 3 out again, for whoever builds the rule by hand: it copies the borrow check without the rule into place and removes `tests/test_borrow_rule.py`, and prints each path. A file that differs from every version the workshop ships is somebody's own work: nothing is changed without `--yes`. Run again it changes nothing. `lab solve 3` and `lab workshop` put the finished rule back. A chapter with no unbuilt version (chapter 4) gets one sentence and exit 2. The guard hook blocks it for the agent. |
| `lab example [day]` | Loads the finished example run of a day (default `practice`) from `docs/example-runs/<day>/` into `runs/<day>/`, for when an agent run is not done in time. It copies `findings.json`, `readiness_pack.md` and `drafts/`, and nothing else. It leaves what the engine wrote alone and never copies, changes or removes `approvals.json` or `confirmations.json`. It refuses (exit 1, nothing copied) when either holds a decision, and while the guard hook's log (`runs/.activity.jsonl`) shows an agent call in the last 90 seconds. Files already there that differ are replaced only with `--yes`. Then it runs the cite check, says how the example scores against the day's reference answer (no model), and prints, in plain words, what still needs doing. Once a person has set a limit the cite check says out of date, not failed (the example was written with no limit), and the closing lines name the draft that is held and say the others can be decided. Exit 0 when it copied, 1 when it refused or the cite check could not run, 2 for a day with no example. Facilitator only: the guard hook blocks it for the agent. |

The one rule that can be built by hand is the approval-ratio rule in `check_03_borrow.py`: approved below `borrow.min_approval_ratio` of requested is a `discrepancy` with route hint
`borrow_under_approval`. It ships finished. The limit starts empty (`null`, source "Not set yet. The desk sets it."): with no limit a partial approval is `missing_evidence` ("No limit set, no verdict."), in the finished version and in the unbuilt one, and a person sets the number with `premarket set`. The unbuilt version keeps the rest: an empty approval is `missing_evidence` and a zero is a `discrepancy`, and a limit that is set is not compared yet. A route hint missing from `config/routing.json` falls back to the default owner. Every test passes with the rule in place and with it taken out. The few that count discrepancies on `sample_day` and the worst days, where J.P. Morgan sits at 0.8 too, ask the engine whether the rule is flagging it (`support.ratio_rule_built()`).

Most workshop agents are built and never used. Two commands, both reading only files in the repo (`--root` picks another repo), say whether this one will be:

| Command | What it does |
|---|---|
| `usage [--days N]` | Counts runs (`run.json` and `history/*/run.json`), findings, drafts, and decisions in `approvals.json`. A draft counts as decided only while its text still matches the fingerprint in the latest decision; if the text changed it is waiting again. A used day is a day with a run and a decision that follows it; a decision counts for the day of the latest run before it. Minutes handed back are used days x `job.minutes_today`, as an upper bound. Writes `runs/usage.md` with one verdict: never used, run but not used, dormant (no run, or no decision by a person, in `dormant_after_trading_days` weekdays; or no run inside `--days N`) or alive. |
| `handover` | Writes `runs/handover.md` for the people who would run it for real: the job, owner and deputy, what Engineering must add to each of the 16 steps (`production` in `workflow.json`, `TO FILL` if absent), every placeholder in `config/`, the latest scorecards, the usage verdict and the next actions. |

## Scenarios and tests

`inputs/`: `sample_day` (the 22 received files, untouched), `best_case`, `worst_case`, `worst_case_t2`, `held_out` (best_case with seven new faults) and `practice` (the workshop's morning: an exact copy of `sample_day` whose `context/run_context.json` adds `"clock_utc": "07:45"`). Every day has an engine key in `evals/golden/`, and `tests/integration/test_golden_keys.py` fails for a day with neither a key nor a reason. `python scripts/build_scenarios.py` rebuilds the last five. Most tests also run on a small day of their own, `tests/fixtures/lab_day` (best_case with the client's borrow example in it): `tests/support.py` puts it beside the shipped days for every test, and it is not a day the product ships.
Expected states live in `tests/acceptance.py`; `python3 tests/make_golden.py` writes `evals/golden/*.engine.json` from them (`sample_day` from the finished engine's output, `practice` from the engine at 07:45 with no borrow limit). Each key says its `settings`: the acceptance days are scored with a limit of 0.9, the practice morning with none. Run `python3 -m unittest discover -s tests`.

## How to add a check

1. Copy a similar file in `premarket/checks/`, for example `check_03_borrow.py`, to `check_17_my_check.py`.
2. Edit `CHECK_ID`, `NAME`, `SOP_STEP`, `STREAM` and `FILES` (CSV names; a missing file gives `missing_evidence` for you).
3. Edit `run(ctx)`: read with `ctx.table("file.csv")`, report what each row shows as `Facts(...)` (what is missing, what is wrong, what explains it), return items from `make_item(...)`. Never pick a state: the classifier does. Cite rows with `row.evidence(...)`. Read limits with `ctx.threshold(section, key)`.
4. Register it in `premarket/checks/__init__.py`. Add its edges to `config/dependencies.json` and, if it has a `route_hint`, a route in `config/routing.json`.
5. Run `python3 -m premarket run worst_case`, add the expected states to `tests/acceptance.py`, run `python3 tests/make_golden.py`, then the tests.
