"""Step 12, approve: a person records a decision on a draft. Nothing is sent: this kit cannot send.

The record keeps the sha256 of the draft exactly as the person saw it, so a draft edited after the
decision no longer matches what was approved.

An approval waits until the cite check has passed on the files as they are now, and a person has confirmed
every problem the agent explained away (premarket/gate.py). When the check says the findings are out of date,
only a draft that carries something out of date waits. A rejection never waits. `confirm` records that
person's word on one explanation.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from premarket import story
from premarket.atomic import write_text
from premarket.gate import (NotExplained, approval_problems, explained, out_of_date_record, read_for_decision,
                            record_confirmation)
from premarket.timeutil import iso_z

# What people type when they copy a command without putting their own name in: never a person who decides.
PLACEHOLDER_NAMES = {"name", "<name>", "your name", "your_name", "yourname"}


def read_approvals(path):
    """The list of decisions on record. Raises ValueError if the file is not a list."""
    if not path.is_file():
        return []
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("%s is not a list of decisions" % path)
    return records


class DraftChanged(Exception):
    """The draft is not the text the person was shown, or not the text the cite check read."""


def saved_as(config_folder, name):
    """(the name as the person saved it, their saved role) for a name typed on the command line, which is not gated: a name nobody saved
    stays as typed, with no role."""
    from premarket import people
    found = people.person_named(config_folder, name) if config_folder is not None else None
    return (found["name"], found.get("role")) if found else (str(name).strip(), None)


def record_decision(folder, draft, by, reject=False, note="", expected_sha256=None, story_at=None, role=None, out_of_date=None):
    """Add one decision to <folder>/approvals.json. Returns (the record, the path it was written to).

    out_of_date, when given, is what the cite check said was out of date as the decision was made ({settings, items}, from
    gate.out_of_date_record): the record keeps it, so an approval made beside out-of-date findings says so.

    draft is the draft file, which must exist. by is the person's name, already checked to be not empty.
    expected_sha256, when given, is the digest of the text the person was shown: if the draft is not that text any
    more, DraftChanged is raised and nothing is written. story_at is the time of the story (07:54) the person sees: the
    record keeps it next to the real UTC time in `at`. role is the role the person had saved when they decided (a key of
    config/desk.json), or None when nobody saved them: the command line is not gated. Raises ValueError when approvals.json is there but
    is not a list of decisions: nothing is written then."""
    path = Path(folder) / "approvals.json"
    records = read_approvals(path)
    digest = hashlib.sha256(draft.read_bytes()).hexdigest()
    if expected_sha256 is not None and str(expected_sha256).strip().lower() != digest:
        raise DraftChanged(draft.name)
    record = {
        "draft": draft.name,
        "sha256": digest,
        "decision": "rejected" if reject else "approved",
        "by": by.strip(),
        "role": role,
        "at": iso_z(datetime.now(timezone.utc)),
        "note": note,
    }
    if story_at:
        record["story_at"] = story_at
    if out_of_date:
        record["out_of_date"] = out_of_date
    records.append(record)
    write_text(path, json.dumps(records, indent=2, ensure_ascii=False) + "\n")
    return record, path


def command_approve(args):
    folder = Path(args.out) / args.scenario
    drafts = folder / "drafts"
    name = Path(args.draft).name
    draft = drafts / name
    if not draft.is_file() and (drafts / (name + ".md")).is_file():
        draft = drafts / (name + ".md")
    if not draft.is_file():
        print("Draft not found: %s. Nothing was recorded." % (drafts / name), file=sys.stderr)
        return 2
    if not args.by.strip():
        print("Say who decides: --by <name>. Nothing was recorded.", file=sys.stderr)
        return 2
    read = read_for_decision(folder, draft.name)       # the check and the draft, each read once for this decision
    if not args.reject:
        problems = approval_problems(folder, Path(args.data_dir) / args.scenario, Path(args.config).resolve().parent,
                                     draft.name, args.scenario, read)
        if problems:
            print("Not approved yet. Nothing was recorded.", file=sys.stderr)
            for problem in problems:
                print("  - " + problem, file=sys.stderr)
            print("You can still reject it: add --reject --note \"<why>\".", file=sys.stderr)
            return 1
    config_folder = Path(args.config).resolve().parent
    by, role = saved_as(config_folder, args.by)
    checked = None if args.reject or read[1] is None else hashlib.sha256(read[1]).hexdigest()      # an approval is of the text read
    try:
        record, path = record_decision(folder, draft, by, args.reject, args.note, checked,
                                       story_at=story.moment(config_folder, "draft_decision"), role=role,
                                       out_of_date=None if args.reject else out_of_date_record(read[0]))
    except DraftChanged:
        print("The draft changed after the cite check read it. Run the cite check again. Nothing was recorded.", file=sys.stderr)
        return 1
    except ValueError as problem:
        print("Cannot read the decisions on record: %s. Nothing was recorded." % problem, file=sys.stderr)
        return 2
    print("Recorded: %s %s by %s (%s)." % (draft.name, record["decision"], record["by"], path))
    print("Nothing was sent. This kit cannot send: a person sends the draft, outside it.")
    return 0


def command_confirm(args):
    """A person's word on one problem the agent explained away: confirmed, or refused with --refuse."""
    folder = Path(args.out) / args.scenario
    entries = explained(folder)
    if args.item is None:
        if not entries:
            print("The last cite check of %s lists nothing the agent explained away." % args.scenario)
            return 0
        print("Explained by the agent. Confirm each one with: python3 -m premarket confirm %s <item> --by <name>" % args.scenario)
        for entry in entries:
            word = entry["confirmation"]
            status = "waiting" if not word or not word["current"] else "%s by %s" % (word["decision"], word["by"])
            print("  %s (engine said %s), finding %s: %s [%s]" % (
                entry["item_id"], entry["engine_state"], entry["finding_id"], entry["explanation"] or "no explanation", status))
        return 0
    if not args.by.strip():
        print("Say who decides: --by <name>. Nothing was recorded.", file=sys.stderr)
        return 2
    config_folder = Path(args.config).resolve().parent
    by, role = saved_as(config_folder, args.by)
    try:
        record, path = record_confirmation(folder, args.item, by, args.refuse, args.note, story_at=story.moment(config_folder, "draft_decision"),
                                           role=role)
    except NotExplained:
        print("%s is not one of the agent's explanations in the last cite check. Run `python3 -m premarket confirm %s` "
              "to list them. Nothing was recorded." % (args.item, args.scenario), file=sys.stderr)
        return 2
    except ValueError as problem:
        print("Cannot read the confirmations on record: %s. Nothing was recorded." % problem, file=sys.stderr)
        return 2
    print("Recorded: %s %s by %s (%s)." % (record["item_id"], record["decision"], record["by"], path))
    return 0
