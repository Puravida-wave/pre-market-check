"""A person's own version of a draft: the text they approve when they changed the agent's words before approving.

The agent's draft in runs/<day>/drafts/ is never changed. The approval record keeps the person's version beside the digest of the
agent's draft as the person read it (premarket/review/approve.py), so Record shows both.

The person's version is held to the checks that read a draft's text, the same code on the same sources:
  - the number check of the cite check (rule 6, premarket/review/verify.py `check_numbers`): every number in it is in the findings of
    the draft's owner, the day itself, or a file:line it points at. The engine's evidence is rebuilt from inputs/ with the run's own
    phase and time, as `cite` rebuilds it;
  - the gate's out-of-date ties (premarket/review/gate.py `out_of_date_in`): while the number check is out of date, a version that
    names, cites or quotes something out of date, or holds letters that only look like plain ones, is held.
The escalation-draft format (`draft_format`) is a note for a person on the agent's draft, never a reason to hold it, so it holds no
person's version either.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from premarket.core.atomic import read_json

MAX_TEXT = 20000      # characters of a person's version


class BadText(Exception):
    """The person's version cannot be recorded: blank, too long, not text, or sent with a rejection."""


def text_problem(text, reject=False):
    """Why a person's version cannot go on the record, in one sentence, or None when it can. None is no version at all."""
    if text is None:
        return None
    if reject:
        return "Your own version of a draft goes only with an approval: a rejection keeps no text."
    if not isinstance(text, str) or not text.strip():
        return "Your version of the draft is empty. Approve the draft as it is, or write your version."
    if len(text) > MAX_TEXT:
        return "Your version of the draft is %d characters long: it may be up to %d." % (len(text), MAX_TEXT)
    try:
        text.encode("utf-8")      # JSON may carry half of a surrogate pair ("\ud800"): a str that no file can hold
    except UnicodeEncodeError:
        return "Your version of the draft holds a character that is not text. Type it again, or approve the draft as it is."
    return None


def need_text(text, reject=False):
    """The person's version as it is, or BadText with the sentence of the rule it broke."""
    problem = text_problem(text, reject)
    if problem:
        raise BadText(problem)
    return text


def is_edit(text, data):
    """True when the person's version differs from the agent's draft (its bytes as read for this decision)."""
    if text is None:
        return False
    return data is None or text.encode("utf-8") != data


def edit_record(text, data):
    """What an approval keeps of the person's version: {edited, text, text_sha256?}. The digest is of the version's UTF-8 bytes."""
    if not is_edit(text, data):
        return {"edited": False, "text": None}
    return {"edited": True, "text": text, "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}


def number_problems(run_folder, inputs_folder, config_folder, draft_name, text, scenario=None):
    """What the cite check's number rule (rule 6) finds in a person's version of one draft, in plain sentences: [] when every number
    in it is in the sources the agent's draft is held to. The findings, the inputs and the config are the ones the last cite check
    fingerprinted (the gate checks that first); the evidence is rebuilt from them with the run's phase and time."""
    from premarket.pipeline.runner import build_evidence
    from premarket.review.verify import CitationChecker, check_numbers

    run_folder, inputs_folder, config_folder = Path(run_folder), Path(inputs_folder), Path(config_folder)
    day = scenario or run_folder.name
    document = read_json(run_folder / "findings.json")
    if not isinstance(document, dict):
        return ["The numbers in your version cannot be checked: the findings cannot be read."]
    run = read_json(run_folder / "run.json")
    run = run if isinstance(run, dict) else {}
    phase = run.get("phase") if isinstance(run.get("phase"), str) else "auto"
    at = run.get("at") if isinstance(run.get("at"), str) else None
    try:
        evidence = build_evidence(day, str(inputs_folder.parent), str(config_folder / "thresholds.json"), phase, at)
    except Exception as problem:   # noqa: BLE001 - a day that cannot be judged again cannot vouch for a person's numbers
        return ["The numbers in your version cannot be checked: the day cannot be judged again (%s)." % problem]
    findings = document.get("findings") if isinstance(document.get("findings"), list) else []
    reviewed = document.get("reviewed") if isinstance(document.get("reviewed"), list) else []
    items = {item["item_id"]: item for check in evidence["checks"] for item in check["items"]}
    failures = []
    check_numbers(findings, {draft_name: text}, evidence, items, CitationChecker(inputs_folder, day),
                  lambda rule, where, message: failures.append((where, message)), reviewed)
    return ["Your version: %s" % message for where, message in failures if where == "drafts/%s" % draft_name]
