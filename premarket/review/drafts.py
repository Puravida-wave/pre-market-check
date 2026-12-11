"""An escalation draft, taken apart into the parts the escalation-draft skill promises (`.claude/skills/escalation-draft/schema.json`).

The agent writes a draft as a markdown file, one per owner: runs/<day>/drafts/<owner>.md. A person reads it, and code checks its
form with this module and the schema (premarket/review/verify.py): who it is for, a subject, what was checked, each fact with the file
and line it came from, the guesses kept apart, what is asked, and when it is rechecked. Words and tone are not checked here:
that is for the judge (.claude/agents/judge.md), and a person reads every draft before it is approved.

    # Escalation draft: Platform Support          the title is free
    **To:** Platform Support
    **Subject:** a line a person can act on from a notification alone
    ## What we checked
    ## What we found                               each line has a `file.csv:4` or `context/handover.md:20` reference
    ## What we think                               guesses, labelled
    ## What we need from you
    ## When we recheck

Every function here returns plain values and never raises: a draft that cannot be taken apart gives a document the schema refuses,
with the reason in plain words.
"""
from __future__ import annotations

import re

SECTIONS = {"what we checked": "checked", "what we found": "found", "what we think": "think", "what we need from you": "ask",
            "when we recheck": "recheck"}
HEADER = re.compile(r"^\*\*(To|Subject):\*\*\s*(.*?)\s*$", re.IGNORECASE)
HEADING = re.compile(r"^(#{2,6})\s+(.*?)\s*#*\s*$")
BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
REFERENCE = re.compile(r"([\w./-]+\.(?:csv|md|txt|json)):(\d+)")


def sources_in(text):
    """The file lines a sentence points at, like `borrow_check.csv:4`, as [{"file", "line"}], each once."""
    return [{"file": name, "line": int(number)} for name, number in dict.fromkeys(REFERENCE.findall(text))]


def items_of(lines):
    """The statements of a section: a bullet or a numbered line is one, and a line that goes on from it joins it. Sub-headings are not."""
    items = []
    for line in lines:
        if not line.strip() or HEADING.match(line):
            continue
        if BULLET.match(line) or not items:
            items.append(BULLET.sub("", line, count=1).strip())
        else:
            items[-1] += " " + line.strip()
    return items


def parse_draft(text, owner):
    """The draft as a dict: owner, to, subject, and the lists checked, found ({text, sources}), think, ask and recheck.

    A part the draft does not have is "" or []: the schema says whether that is allowed. `owner` is the name of the draft's file
    without .md, which is what the approval gate names the draft by."""
    document = {"owner": owner, "to": "", "subject": "", "checked": [], "found": [], "think": [], "ask": [], "recheck": []}
    current, held = None, {key: [] for key in SECTIONS.values()}
    for line in str(text).splitlines():
        header = HEADER.match(line.strip())
        heading = HEADING.match(line)
        if header and current is None:
            document[header.group(1).lower()] = header.group(2)
        elif heading and len(heading.group(1)) == 2:
            current = SECTIONS.get(heading.group(2).strip().lower().rstrip(":"))
        elif current is not None:
            held[current].append(line)
    for key in ("checked", "think", "ask", "recheck"):
        document[key] = items_of(held[key])
    document["found"] = [{"text": item, "sources": sources_in(item)} for item in items_of(held["found"])]
    return document
