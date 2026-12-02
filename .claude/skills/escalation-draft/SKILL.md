---
name: escalation-draft
description: Write one escalation message per owner from the findings: facts with a source, guesses labelled, what is asked and when it is rechecked. Use at the drafting step, after the cite check has passed on the findings, for every finding that is a discrepancy, missing evidence or a technical failure.
argument-hint: "<day>"
---

# Escalation draft

Arguments: `$ARGUMENTS`

Use it when findings are written and the number check has passed, and an owner has to act or answer.

Required reads: `runs/<day>/findings.json`.

Steps, in this order:

1. Group the findings that need action by owner. One draft per owner, never one per finding. A `known_explanation` or `not_yet_due` finding needs no draft.
2. Write `runs/<day>/drafts/<owner>.md`, with these parts, in this order, under these headings:
   - `# Escalation draft: <owner>`, then `**To:**` and `**Subject:**`. The subject names what is wrong and who or what it is about, so the owner can act on it from a notification alone.
   - `## What we checked`: what was looked at, in one or two lines.
   - `## What we found`: facts only. Each line ends with the file and line it was read from, like `borrow_check.csv:5`. Copy numbers and times from those rows.
   - `## What we think`: guesses, each starting "This is a guess, not a fact:". Nothing that is a guess goes under What we found.
   - `## What we need from you`: numbered, each a thing the owner can do.
   - `## When we recheck`: a time or an event.
3. If nothing needs escalating, write no draft and say so.
4. Run `python3 -m premarket cite <day>` after the last draft is written. Fix what it says. Run it again after the last fix.

Rules, once:

- List files with Glob or Read. Never run `ls`: Bash is for the engine's own commands only.
- Every number in a draft is in a finding of that owner or in a row it points at. Never work one out.
- Nothing is sent, and no draft claims that anything was done: you read and check, a person decides. You cannot approve a draft.
- Every part of a draft follows `schema.json` once `premarket/drafts.py` takes it apart. `examples/` holds finished drafts with their parts.
