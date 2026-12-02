# Example run: practice (the saved run)

This is the saved run for the practice morning. It is loaded when a person's own agent run fails or runs into a rate limit: the app's **Use the saved run** button (`POST /api/runs/practice/use-saved`), or `python3 -m premarket lab example practice` for the facilitator. It is hand-written, like the example run it was built from: it is not a recorded agent run. A person wrote the findings, the readiness pack and the drafts so that they read well and pass the cite check. `saved_activity.jsonl` is the log of the calls such a run makes, written the same way.

## The morning

The 22 files are the client's own, exactly as they arrived, and every market is judged at 07:45 UTC (`clock_utc` in `inputs/practice/context/run_context.json`).

- London and Xetra open at 08:00. At 07:45 they are pre-open and their checks are due.
- New York opens at 14:30. Its checks are not due yet, so ENG-003's order router, down since 07:28 (`iota_services.csv`, line 8), is **not yet due**: F-T3R says so and asks ATI to check again before 14:30. ATI is told at once, as an open incident. At 14:15 the same router is a blocking discrepancy.
- Tokyo traded from 00:00 to 06:30 after Tuesday's holiday and is closed.

## What the saved run shows

- UBS has not answered (`borrow_check.csv`, line 5): missing evidence, Broker. A blank is never read as zero.
- J.P. Morgan was approved 61,200,000 of 76,500,000 (`borrow_check.csv`, line 4), and Goldman Sachs 118,500,000 of 125,000,000 (line 2). The borrow limit starts unset, so neither has a verdict: **no limit set, no verdict**, which is missing evidence, owner Broker (F-10, F-10G).
- The AAPL restriction is not live (`risk_instruction_changes.csv`, line 3): discrepancy, Execution desk.
- The London market data alert, Critical and not acknowledged since 07:42 (`alerts_check.csv`, line 2): discrepancy, Platform Support. The feed heartbeat is back at 1.00 (`feed_health_check.csv`, line 2).
- The Epsilon break, 41,000 against 42,000, is linked to the suggested buy MT-0004514 in one finding (F-T2). The engine joins both with the restriction on account 00034567.
- With the limit unset and the checks run at 07:45, the cite check passes all six rules.

## The two changes to the example run it was built from

1. **No limit set, no verdict.** The example was made for a morning where J.P. Morgan was a discrepancy against a limit. Since the limit starts unset, F-10 is now missing evidence, and F-10G (Goldman Sachs) is new, because the same rule gives it no verdict either. The Broker draft and the readiness pack say the same. A person who sets the limit after loading, then runs the checks again, gets a different engine answer than these findings: set the limit and run the agent again, or the cite check says which finding is out of date.
2. **One deliberate miss.** `saved_activity.jsonl` is the log of the calls the saved run made: the engine run, the four helpers, 20 files opened, then the findings, the pack, the five drafts and the cite check. It never opens `context/handover.md`, although the findings quote it, the AAPL restriction among them (F-13 and F-T2 quote line 16: "Approval was still outstanding at handover"). So the path check fails on one line, "Opened every file it cited before it wrote the findings", and names `inputs/practice/context/handover.md`. Every other line passes. The same rows are what the findings cite and the cite check reopens, so the number check passes: the miss is in the path, not in the answer.

## What it does not show

- No decision is recorded. Nothing is approved or confirmed: a person does that. Loading the saved run refuses while any decision is on record, and it never changes one.
- A model's own work. The saved findings, drafts and calls are written by hand, so a person who reads them is reading an example of a good morning, not what the agents did.
