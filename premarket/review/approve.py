"""Step 13, approve: a person records a decision on a draft. Nothing is sent: this kit cannot send.

The record keeps the sha256 of the draft exactly as the person saw it, so a draft edited after the
decision no longer matches what was approved.

An approval waits until the cite check has passed on the files as they are now, and a person has confirmed
every problem the agent explained away (premarket/review/gate.py). When the check says the findings are out of date,
only a draft that carries something out of date waits. A rejection never waits. `confirm` records that
person's word on one explanation.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from premarket.core import story
from premarket.core.atomic import parse_json, write_text
from premarket.core.recording import Recording
from premarket.review import edited
from premarket.review.gate import NotExplained, approval_problems, explained, out_of_date_record, read_for_decision, record_confirmation
from premarket.core.timeutil import iso_z

def read_approvals(path):
    """The list of decisions on record. Raises ValueError if the file is not a list."""
    if not path.is_file():
        return []
    records = parse_json(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("%s is not a list of decisions" % path)
    return records


class DraftChanged(Exception):
    """The draft is not the text the person was shown, or not the text the cite check read."""


def saved_as(config_folder, name):
    """(the name as the person saved it, their saved role) for a name typed on the command line, which is not gated: a name nobody saved
    stays as typed, with no role."""
    from premarket.core import people
    found = people.person_named(config_folder, name) if config_folder is not None else None
    return (found["name"], found.get("role")) if found else (str(name).strip(), None)


def prepare_decision(folder, draft, by, reject=False, note="", expected_sha256=None, story_at=None, role=None, out_of_date=None,
                     edited_text=None):
    """The change that adds one decision to <folder>/approvals.json, to be used as `with prepare_decision(...) as change`: when the
    `with` has begun, everything is checked and `change.record` is the decision, and `change.write()` writes it.

    out_of_date, when given, is what the cite check said was out of date as the decision was made ({settings, items}, from
    gate.out_of_date_record): the record keeps it, so an approval made beside out-of-date findings says so.

    draft is the draft file, which must exist. by is the person's name, already checked to be not empty.
    expected_sha256, when given, is the digest of the text the person was shown: if the draft is not that text any
    more, DraftChanged is raised and nothing is written. story_at is the time of the story (07:54) the person sees: the
    record keeps it next to the real UTC time in `at`. role is the role the person had saved when they decided (a key of
    config/desk.json), or None when nobody saved them: the command line is not gated. Raises ValueError when approvals.json is there but
    is not a list of decisions: nothing is written then.

    edited_text is the person's own version of the draft, when they changed its words before approving (premarket/review/edited.py):
    the record keeps it as `text` with its `text_sha256` and `edited` true, beside `sha256`, still the digest of the agent's draft as
    the person read it. A version the same as the draft, or none, is `edited` false and `text` null. The draft's file is never changed.
    Raises edited.BadText, before anything is read, for a version that is blank, longer than edited.MAX_TEXT or given with a rejection.
    The caller gates the version first: gate.approval_problems(..., text=edited_text)."""
    path = Path(folder) / "approvals.json"
    edited.need_text(edited_text, reject)

    def check():
        records = read_approvals(path)
        data = draft.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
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
        record.update(edited.edit_record(None if reject else edited_text, data))
        if story_at:
            record["story_at"] = story_at
        if out_of_date:
            record["out_of_date"] = out_of_date
        records.append(record)
        return record, lambda: write_text(path, json.dumps(records, indent=2, ensure_ascii=False) + "\n")

    return Recording(Path(folder).parent, path, check)


def record_decision(folder, draft, by, reject=False, note="", expected_sha256=None, story_at=None, role=None, out_of_date=None,
                    edited_text=None):
    """Add one decision to <folder>/approvals.json. Returns (the record, the path it was written to). See prepare_decision."""
    with prepare_decision(folder, draft, by, reject, note, expected_sha256, story_at, role, out_of_date, edited_text) as change:
        change.write()
    return change.record, change.path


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
