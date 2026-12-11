---
paths:
  - "premarket/dashboard/**"
  - "premarket/webapp/src/**"
  - "tests/test_dashboard_*.py"
  - "tests/dashboard_support.py"
  - "scripts/check_dashboard.py"
---

# Directions for the coding agent: the desk dashboard

These apply when you change the desk dashboard: its server (`premarket/dashboard/`), its screens and the library both apps share (`premarket/webapp/src/`), or its tests. The contract is `docs/dashboard/contract.md`. The owner asked for these directions; you never change this file.

## The bar

Production-ready. No shortcut, and no pattern you would not want a desk's engineers to copy. Nothing exists twice.

## Before you change anything

1. Read the part of `docs/dashboard/contract.md` your change touches. If the change needs the contract to say something new, stop: a person changes the contract first.
2. Take one finding or one feature, and say which. Finish it before the next.
3. Write the test that fails first, run it, and show that it fails for the reason you mean.

## While you change it

- **The layers.** An endpoint speaks HTTP. A view builds an answer. The seam, `premarket/dashboard/source/`, is the only place that touches a file, to read it and to write it: it answers plain values, raises its own errors, and imports nothing of `premarket/server/`. An action checks, then asks the seam to record.
- **The record.** Every check comes before the desk-log line, the line before the record, and nothing is ever put back. A damaged file is never read as empty: the change is refused and what is on file stays.
- **Could not read is not nothing.** A part that cannot be read is null with an entry in `problems`, and the screen says so. Never an empty list, never 0, never "has not run".
- **A person decides on what they read.** A draft's `sha256`, an explanation's `digest`, a market's `digest`: without the current one, nothing is recorded.
- **The page.** Every answer goes through a reader from `unknown`. The page counts the rows it shows and works out nothing else. Ids are the server's. The token stays in memory.
- **Shared code** (`premarket/server/`, the engine, `src/shared/`). Practice must answer as it did. Run its own tests after every change, and tell the person each way it now answers differently.
- **The size limits are not targets to dodge.** A function cut into numbered helpers, or a line of 300 characters, keeps the letter and breaks the rule.

## Never

- Switch a check off: no `any`, no cast, no ts-ignore, no skipped test, no test without an assert, no `except Exception` without a written reason.
- Change a test, a recorded answer, a rule or an exceptions list to make something pass. Never relax a reader so that an answer fits.
- Add to an exceptions list. A person does, with the reason beside it.
- Say it is done while `python3 scripts/check_dashboard.py` is red, or before you ran it.
- Rewrite code that is being reviewed. Finish one finding, run the checks, then take the next.

## After the change

- Run `python3 scripts/check_dashboard.py` and show its last lines.
- Say what a person now sees that they did not see before, and what Practice answers differently, if anything.
