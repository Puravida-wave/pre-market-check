"""The gate before a person approves a draft, and the person's confirmations of the agent's downgrades.

A draft can be approved only when all of these hold:
  1. the last cite check passed, or its one result is out of date and it is shown that nothing out of date is in this
     draft: a setting moved after the agents wrote, and the check says which findings and new items that touches and,
     from the engine's own evidence, what ties each to a draft: its owners, the rows it rests on, the figures in those
     rows and the names of its items. A draft of one of those owners, a draft of an owner whose finding cites one of the
     rows, and a draft that names one of them, quotes one of the figures or cites one of the rows are held. Whenever
     that cannot be shown for every draft, every draft is held (cannot_be_told). A check that failed holds every draft;
  2. that check looked at the files as they are now: the findings, this draft, the inputs and the config
     are the ones it fingerprinted;
  3. every engine problem the agent called known_explanation has been confirmed by a named person.
Rejecting is never blocked. A person can always say no.

One decision reads the check once and the draft once (read_for_decision): the gate's answer, the names it looks for and the
digest that goes on the record are all of those same bytes.

The agents write the findings and every draft, and may be wrong or steered by a data file. So the narrowing in rule 1
rests on what they cannot shape: the engine's evidence, the routing table and the exact name of each draft's file. The
agent can write none of the other files this reads or writes: the guard hook lets it write only its findings, its pack
and its drafts in runs/.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from premarket.core.atomic import parse_json, read_json, write_text
from premarket.core.numbers import figures, number_value
from premarket.core.recording import Recording
from premarket.core.textutil import plural
from premarket.core.timeutil import iso_z
from premarket.review import edited

CONFIRMATIONS = "confirmations.json"


# ---- fingerprints --------------------------------------------------------------------------------------------
def file_digest(path):
    path = Path(path)
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def folder_digest(folder):
    """One digest for every file under a folder: names and contents. None when the folder is not there."""
    folder = Path(folder)
    if not folder.is_dir():
        return None
    digest = hashlib.sha256()
    for path in sorted(p for p in folder.rglob("*") if p.is_file() and not p.is_symlink()):
        digest.update(path.relative_to(folder).as_posix().encode("utf-8") + b"\0")
        digest.update(path.read_bytes() + b"\0")
    return digest.hexdigest()


CHECK_CONFIG = ("thresholds.json", "routing.json", "dependencies.json")   # what the checks and the cite check read


def config_digest(config_folder):
    """One digest for the config the checks use. The judge's and the scheduler's settings are left out: changing
    them changes no finding, so it must not close the gate."""
    folder = Path(config_folder)
    if not folder.is_dir():
        return None
    digest = hashlib.sha256()
    for name in CHECK_CONFIG:
        digest.update(name.encode("utf-8") + b"\0" + ((folder / name).read_bytes() if (folder / name).is_file() else b"") + b"\0")
    return digest.hexdigest()


def read_agent_files(run_folder):
    """(findings.json as bytes, or None when it is not there; {draft file name: its bytes}): the files the agents write, each read
    once. The cite check checks these bytes and fingerprints these same bytes, so nothing written meanwhile is covered by it."""
    run_folder = Path(run_folder)
    try:
        findings = (run_folder / "findings.json").read_bytes()
    except OSError:
        findings = None
    drafts = {}
    for path in draft_files(run_folder):
        try:
            drafts[path.name] = path.read_bytes()
        except OSError:
            continue        # a draft that cannot be read gets no fingerprint, so it cannot be approved
    return findings, drafts


def draft_files(run_folder):
    folder = Path(run_folder) / "drafts"
    return sorted(path for path in folder.glob("*.md") if path.is_file()) if folder.is_dir() else []


def fingerprints(findings, drafts, inputs_folder, config_folder):
    """What a cite check looked at, so an approval can tell whether anything changed since: the bytes it read of the findings and of
    each draft (read_agent_files), and the inputs and the config as they are when this is called, which is before the check reads them."""
    return {
        "findings": hashlib.sha256(findings).hexdigest() if findings is not None else None,
        "drafts": {name: hashlib.sha256(data).hexdigest() for name, data in drafts.items()},
        "inputs": folder_digest(inputs_folder),
        "config": config_digest(config_folder),
    }


# ---- downgrades a person confirms ----------------------------------------------------------------------------
def entry_digest(entry):
    """What a confirmation is about. If the agent changes the explanation or its citations, it no longer matches."""
    keep = {key: entry.get(key) for key in ("item_id", "engine_state", "finding_id", "explanation", "citations")}
    return hashlib.sha256(json.dumps(keep, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def read_confirmations(run_folder):
    """The confirmations on record. Raises ValueError when the file is there but is not a list."""
    path = Path(run_folder) / CONFIRMATIONS
    if not path.is_file():
        return []
    records = parse_json(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("%s is not a list of confirmations" % path)
    return records


def latest_confirmations(records):
    """{item_id: the last record for it}."""
    latest = {}
    for record in records:
        if isinstance(record, dict) and isinstance(record.get("item_id"), str):
            latest[record["item_id"]] = record
    return latest


def explained(run_folder, check=None):
    """The agent's downgrades from the last cite check, each with the person's latest word on it. `check` is the cite check when
    it was already read for a decision.

    confirmation is None when nobody has looked, else the record plus current: false when the agent has
    changed the explanation since."""
    if check is None:
        check = read_json(Path(run_folder) / "citation_check.json")
    entries = check.get("explained_by_agent") if isinstance(check, dict) else None
    try:
        latest = latest_confirmations(read_confirmations(run_folder))
    except ValueError:
        latest = {}
    found = []
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict):
            continue
        digest = entry_digest(entry)
        record = latest.get(entry.get("item_id"))
        confirmation = None
        if record:
            confirmation = {"decision": record.get("decision"), "by": str(record.get("by") or ""),
                            "at": str(record.get("at") or ""), "note": str(record.get("note") or ""),
                            "current": record.get("digest") == digest}
            for key in ("role", "story_at"):      # the role the person had saved when they decided, and the time of the story they saw
                if isinstance(record.get(key), str) and record[key]:
                    confirmation[key] = record[key]
        found.append(dict(entry, digest=digest, confirmation=confirmation))
    return found


class NotExplained(Exception):
    """The item is not one of the agent's downgrades in the last cite check."""


class EntryChanged(Exception):
    """The explanation is not the one the person was shown."""


def prepare_confirmation(run_folder, item_id, by, refuse=False, note="", expected_digest=None, story_at=None, role=None):
    """The change that adds a person's word on one downgrade to <run>/confirmations.json, used as `with prepare_confirmation(...) as
    change`: when the `with` has begun everything is checked, `change.record` is the word and `change.write()` writes it. The record
    keeps the role the person had saved (None when nobody saved them: the command line is not gated) and, like a decision on a draft,
    the time of the story they saw.

    Raises NotExplained, EntryChanged, or ValueError when confirmations.json cannot be read. Nothing is written then."""
    path = Path(run_folder) / CONFIRMATIONS

    def check():
        entry = next((e for e in explained(run_folder) if e.get("item_id") == item_id), None)
        if entry is None:
            raise NotExplained(item_id)
        if expected_digest is not None and str(expected_digest).strip().lower() != entry["digest"]:
            raise EntryChanged(item_id)
        records = read_confirmations(run_folder)
        record = {"item_id": item_id, "finding_id": entry.get("finding_id"), "engine_state": entry.get("engine_state"),
                  "digest": entry["digest"], "decision": "refused" if refuse else "confirmed", "by": by.strip(), "role": role,
                  "at": iso_z(datetime.now(timezone.utc)), "note": note}
        if story_at:
            record["story_at"] = story_at
        records.append(record)
        return record, lambda: write_text(path, json.dumps(records, indent=2, ensure_ascii=False) + "\n")

    return Recording(Path(run_folder).parent, path, check)


def record_confirmation(run_folder, item_id, by, refuse=False, note="", expected_digest=None, story_at=None, role=None):
    """Add a person's word on one downgrade to <run>/confirmations.json. Returns (record, path). See prepare_confirmation."""
    with prepare_confirmation(run_folder, item_id, by, refuse, note, expected_digest, story_at, role) as change:
        change.write()
    return change.record, change.path


def is_out_of_date(check):
    """True for a number check whose one result is out of date: nothing failed, and a setting moved after the agents wrote."""
    return check.get("status") == "out_of_date" and not check.get("failures")


def checked_notes(run_folder, inputs_folder, config_folder):
    """Which of the agents' notes the last number check stands behind: None when it stands behind none (it failed, a file changed
    since, or there is no check), else the names of the findings whose notes stay held. An empty set means every note is checked.

    A note is held when its finding is out of date, and also when the note itself (the title and next action the board shows, or a
    reviewed entry's verdict) or the finding's citations name, quote or cite what an out-of-date entry records: the words about a
    thing that is out of date are held wherever the agents put them. A finding is named as the check names it: its finding_id,
    `finding #N`, or `reviewed <item id>`."""
    run_folder = Path(run_folder)
    check = read_json(run_folder / "citation_check.json")
    if not isinstance(check, dict) or check.get("failures"):
        return None
    passed = check.get("ok") is True and check.get("status", "pass") == "pass"
    if not passed and not is_out_of_date(check):
        return None
    try:
        data = (run_folder / "findings.json").read_bytes()
    except OSError:
        return None
    prints = check.get("fingerprints")
    if not (isinstance(prints, dict) and prints.get("findings") == hashlib.sha256(data).hexdigest()
            and prints.get("inputs") == folder_digest(inputs_folder) and prints.get("config") == config_digest(config_folder)):
        return None
    if passed:
        return frozenset()
    entries = out_of_date_entries(check.get("out_of_date") if isinstance(check.get("out_of_date"), dict) else {})
    try:
        document = parse_json(data.decode("utf-8"))
    except ValueError:
        return None
    if not entries or not isinstance(document, dict):
        return None      # it does not say which findings, or what ties them to a note: no note is shown
    held = {entry["label"] for entry in entries if not entry["new"]}
    for name, text, citations in notes_of(document):
        words, cited, quoted = words_of(text), rows_cited(text) | rows_of(citations), figures(text)
        if any(text_tie(entry, words, cited, quoted) for entry in entries):
            held.add(name)
    return frozenset(held)


def notes_of(document):
    """(name, the words the board shows, citations) for each finding and reviewed entry of findings.json, named as the check names them."""
    for position, finding in enumerate(document.get("findings") if isinstance(document.get("findings"), list) else [], start=1):
        if isinstance(finding, dict):
            yield (str(finding.get("finding_id") or "finding #%d" % position),
                   "%s\n%s" % (finding.get("title") or "", finding.get("next_action") or ""), finding.get("citations"))
    for position, entry in enumerate(document.get("reviewed") if isinstance(document.get("reviewed"), list) else [], start=1):
        if isinstance(entry, dict):
            yield "reviewed %s" % (entry.get("item_id") or "#%d" % position), str(entry.get("verdict") or ""), entry.get("citations")


# ---- what is out of date, draft by draft -----------------------------------------------------------------------
def fold(text):
    return " ".join(str(text or "").split()).casefold()


LOOK_ALIKE = str.maketrans({"0": "o", "1": "l", "I": "l", "|": "l"})
WORD = re.compile(r"[^\W_]+")
CITED = re.compile(r"([\w./\-]+\.(?:csv|md|txt|json))((?:\W{0,4}(?:lines?|rows?|and|to)?\W{0,3}\d+)+)")
FIGURE = re.compile(r"[-+]?(\d[\d,]*)(\.\d+)?")
LONG_NAME = 6       # a name of this many letters and digits is also found inside a longer word


def plain(text):
    """Text as it is compared: each character in its plain form (a full-width B is a B, `&#45;` is a hyphen), marks and characters
    nobody sees dropped."""
    spelled = unicodedata.normalize("NFKD", html.unescape(str(text or "")))
    return "".join(char for char in spelled if unicodedata.category(char) not in ("Mn", "Cf"))


def odd_letters(text):
    """The letters and digits of a text that are not plain ones: a Cyrillic o reads as an o on screen and is not one."""
    return sorted({char for char in plain(text) if char.isalnum() and not char.isascii()})


def words_of(text):
    """The runs of letters and digits of a text, with what reads alike made alike: case, a zero for an o, a one for an l, rn for m."""
    return WORD.findall(plain(text).translate(LOOK_ALIKE).casefold().replace("rn", "m").replace("vv", "w"))


def names_it(words, name):
    """True when a text (its words_of) names something: the same letters and digits in a row, however they are spaced, joined or
    cased. `F-10` is not found in `F-100`, and `J.P. Morgan` is found in `JP Morgan` and in `JPMorgan's`."""
    wanted = "".join(words_of(name))
    if not wanted:
        return False
    if len(wanted) >= LONG_NAME and wanted in "".join(words):
        return True
    for start in range(len(words)):
        run = ""
        for word in words[start:]:
            run += word
            if run == wanted:
                return True
            if len(run) >= len(wanted):
                break
    return False


def file_key(name):
    """A file's name as it is compared: the name alone, spelled as words_of spells it."""
    return "".join(words_of(str(name).rsplit("/", 1)[-1]))


def rows_cited(text):
    """The file lines a text points at, as {(file_key, line)}: `borrow_check.csv:4`, `borrow_check.csv line 4` and every line of
    `borrow_check.csv:2-5`."""
    found = set()
    for cited in CITED.finditer(plain(text).casefold()):
        name = file_key(cited.group(1))
        numbers = [(number.start(), number.end(), int(number.group())) for number in re.finditer(r"\d+", cited.group(2))]
        for position, (start, _, line) in enumerate(numbers):
            found.add((name, line))
            if position:
                _, before_end, first = numbers[position - 1]
                if re.fullmatch(r"\s*(?:to|[^\w\s,;]{1,2})\s*", cited.group(2)[before_end:start]) and 0 < line - first <= 500:
                    found.update((name, between) for between in range(first, line))
    return found


def rows_of(citations):
    """The rows a list of citations points at, as {(file_key, line)}."""
    found = set()
    for citation in citations if isinstance(citations, list) else []:
        line = citation.get("line") if isinstance(citation, dict) else None
        if isinstance(line, str) and line.strip().isdigit():
            line = int(line)
        if isinstance(line, int) and not isinstance(line, bool) and isinstance(citation.get("file"), str):
            found.add((file_key(citation["file"]), line))
    return found


def figure_of(cell):
    """A cell of a row as the figure it is, without its sign, or None when it is not a plain number."""
    found = FIGURE.fullmatch(str(cell).strip())
    return number_value(found.group(1), found.group(2)) if found else None


def text_tie(entry, words, cited, quoted):
    """How a text carries one thing that is out of date: ("names", the name), ("cites", "file:line") or ("quotes", the figure); None
    when it does not. `words`, `cited` and `quoted` are the text's words_of, the rows it points at and the figures it holds."""
    named = next((name for name in [entry["label"]] + entry["item_ids"] + entry["values"] if names_it(words, name)), None)
    if named is not None:
        return "names", named
    row = next((row for row in entry["rows"] if (file_key(row["file"]), row["line"]) in cited), None)
    if row is not None:
        return "cites", "%s:%d" % (row["file"], row["line"])
    figure = next((cell for cell in entry["figures"] if figure_of(cell) is not None and figure_of(cell) in quoted), None)
    return ("quotes", figure) if figure is not None else None


def what_moved(behind):
    """'the borrow limit was not set and is now 0.85', from the check's own words, or plain words when it has none."""
    moved = [str(words) for words in behind.get("settings") or [] if str(words).strip()]
    return "; ".join(moved) if moved else "a setting moved"


def routing_owners(config_folder):
    """The owners config/routing.json names, written exactly as it writes them, or None when the table cannot be read."""
    document = read_json(Path(config_folder) / "routing.json")
    routes = document.get("routes") if isinstance(document, dict) else None
    if not isinstance(routes, dict):
        return None
    return {route["owner"] for route in routes.values() if isinstance(route, dict) and isinstance(route.get("owner"), str)}


def out_of_date_entries(behind):
    """What an out-of-date check lists, as [{label, new, item_ids, written_for, owners, cited_by, rows, figures, values, problems}],
    or None when it does not say, for every entry, whose it is and what ties it to a draft."""
    findings, new_items, new_links = behind.get("findings"), behind.get("new_items"), behind.get("new_item_links")
    if not isinstance(findings, list) or not isinstance(new_items, list) or not isinstance(new_links, dict):
        return None
    listed = [(entry, False) for entry in findings]
    listed += [(dict(new_links[item_id], finding_id=item_id, item_ids=[item_id]), True)
               for item_id in new_items if isinstance(item_id, str) and isinstance(new_links.get(item_id), dict)]
    entries = []
    for entry, new in listed:
        if not isinstance(entry, dict) or not isinstance(entry.get("finding_id"), str):
            return None
        owners = [name.strip() for name in entry.get("owners") or [] if isinstance(name, str) and name.strip()] \
            if isinstance(entry.get("owners"), list) else []
        lists = {key: entry.get(key) for key in ("cited_by", "rows", "figures", "values", "item_ids")}
        if not owners or not all(isinstance(value, list) for value in lists.values()):
            return None
        if not all(isinstance(row, dict) and isinstance(row.get("file"), str) and isinstance(row.get("line"), int) for row in lists["rows"]):
            return None
        entries.append({"label": entry["finding_id"], "new": new, "item_ids": [str(item_id) for item_id in lists["item_ids"]],
                        "written_for": entry.get("written_for"), "owners": owners, "rows": lists["rows"],
                        "cited_by": [str(name) for name in lists["cited_by"]], "figures": [str(cell) for cell in lists["figures"]],
                        "values": [str(value) for value in lists["values"]],
                        "problems": [str(problem) for problem in entry.get("problems") or []] if isinstance(entry.get("problems"), list) else []})
    return entries if len(entries) == len(findings) + len(new_items) else None


def cannot_be_told(entries, run_folder, config_folder, read=None):
    """Why it cannot be shown, draft by draft, what is out of date in each: one plain clause, or None when it can be shown.

    It cannot when the check does not say what is out of date and whose it is, when the routing table cannot be read, when a draft
    is not named exactly for an owner in that table, cannot be read or holds letters that only look like plain ones, when the
    owner an out-of-date finding was written for has no draft, and when something out of date belongs to owners none of whom has
    a draft. Then every draft is held. `read` holds the bytes of drafts already read: {file name: bytes}."""
    if not entries:
        return "the number check does not say what is out of date and whose it is"
    owners = routing_owners(config_folder)
    if owners is None:
        return "the routing table cannot be read"
    names = [path.name for path in draft_files(run_folder)]
    for name in names:
        if name[:-3] not in owners:
            return "the draft %s is not named for an owner in the routing table%s" % (
                name, "" if name.isascii() else " (its name reads %s)" % ascii(name))
        try:
            data = (read or {}).get(name)
            odd = odd_letters((data if data is not None else (Path(run_folder) / "drafts" / name).read_bytes()).decode("utf-8"))
        except (OSError, UnicodeDecodeError):
            return "the draft %s cannot be read" % name
        if odd:
            return "the draft %s holds letters that only look like plain ones (%s)" % (name, ", ".join(ascii(char) for char in odd[:3]))
    for entry in entries:
        written_for = entry["written_for"].strip() if isinstance(entry["written_for"], str) else ""
        if not entry["new"] and written_for and "%s.md" % written_for not in names:
            return "%s was written for %s, and no draft is named for that owner" % (entry["label"], written_for)
        if not any("%s.md" % owner in names for owner in entry["owners"]):
            return "%s is for %s, and no draft is named for %s" % (
                entry["label"], join_words(entry["owners"]), "that owner" if len(entry["owners"]) == 1 else "any of them")
    return None


def out_of_date_in(check, run_folder, config_folder, draft_name, data=None):
    """What an out-of-date number check found against one draft: (its ties to what is out of date, why it cannot be told, or None
    when it can). `data` is the draft's bytes when they were already read for this decision; without it they are read here, once.

    A draft is one owner's (runs/<day>/drafts/<owner>.md). A tie is {entry, how, what}. The draft carries something out of date
    when its owner is one of that thing's owners ("written" for the owner the finding was written for, else "owner"), when a
    finding of its owner cites one of its rows ("cited_by"), when its text names the finding, one of its items or the name of an
    item ("names"), cites one of the rows the engine's evidence rests on ("cites") or quotes a figure from those rows ("quotes").
    The owners, rows, figures and names are the check's, taken from the engine's evidence, not from what the agents wrote about
    their own work."""
    behind = check.get("out_of_date") if isinstance(check.get("out_of_date"), dict) else {}
    entries = out_of_date_entries(behind)
    if data is None:
        data = read_for_decision(run_folder, draft_name)[1]
    untold = cannot_be_told(entries, run_folder, config_folder, {draft_name: data})
    if untold is None and (data is None or draft_name not in [path.name for path in draft_files(run_folder)]):
        untold = "%s is not one of the day's drafts" % draft_name
    try:
        text = data.decode("utf-8") if untold is None else ""
    except UnicodeDecodeError:
        untold = "the draft %s cannot be read" % draft_name
    if untold is not None:
        return [], untold
    owner, words, cited, quoted, ties = fold(draft_name[:-3]), words_of(text), rows_cited(text), figures(text), []
    for entry in entries:
        if owner in (fold(name) for name in entry["owners"]):
            tie = ("written" if entry["new"] or fold(entry["written_for"]) == owner else "owner", draft_name[:-3])
        elif owner in (fold(name) for name in entry["cited_by"]):
            tie = ("cited_by", draft_name[:-3])
        else:
            tie = text_tie(entry, words, cited, quoted)
        if tie is not None:
            ties.append({"entry": entry, "how": tie[0], "what": tie[1]})
    return ties, None


def held_sentence(ties, moved):
    """One short sentence for a held draft: each thing that is out of date named once, and why this draft carries it said once."""
    findings = [tie["entry"] for tie in ties if not tie["entry"]["new"]]
    new = [tie["entry"]["label"] for tie in ties if tie["entry"]["new"]]
    one = len(ties) == 1
    said = []
    if findings:
        said.append("%s %s written before a setting moved" % (join_words([entry["label"] for entry in findings]),
                                                              "was" if len(findings) == 1 else "were"))
    if new:
        said.append("the checks now flag %s and no finding covers %s" % (join_words(new), "it" if len(new) == 1 else "them"))
    items = "its item is" if one and len(ties[0]["entry"]["item_ids"]) == 1 else "its items are" if one else "their items are"
    reasons = {"owner": " and %s or were %%s's" % items, "cited_by": " and a finding of %%s cites %s" % ("its rows" if one else "their rows"),
               "names": " and this draft names %s", "cites": " and this draft cites %s", "quotes": " and this draft quotes %s"}
    why = list(dict.fromkeys(reasons[tie["how"]] % tie["what"] for tie in ties if tie["how"] in reasons))
    return "This draft is out of date: %s (%s)%s. Run the agents again." % (", and ".join(said), moved, "".join(why))


def tie_detail(tie):
    """The whole of one tie, for a person who asks: what is out of date, what the check found, and why this draft carries it."""
    entry = tie["entry"]
    why = {"written": "" if entry["new"] else "It was written for %s.", "owner": "The checks give or gave its items to %s.",
           "cited_by": "A finding of %s cites one of its rows.", "names": "This draft names %s.", "cites": "This draft cites %s.",
           "quotes": "This draft quotes %s, a figure from its rows."}[tie["how"]]
    if entry["new"]:
        what = "%s: the checks now flag it for %s, and no finding covers it." % (entry["label"], join_words(entry["owners"]))
    else:
        items = " (%s)" % ", ".join(entry["item_ids"]) if entry["item_ids"] else ""
        what = "%s%s: %s." % (entry["label"], items, "; ".join(entry["problems"]) or "it was written before a setting moved")
    return ("%s %s" % (what, why % tie["what"] if "%s" in why else why)).strip()


def out_of_date_note(run_folder, inputs_folder, config_folder, draft_name):
    """The sentence to show beside a draft that can be approved while the number check is out of date: how much is out of date
    elsewhere, why, and what code checked of this draft, no more. None when the check is not out of date or the draft is held."""
    run_folder = Path(run_folder)
    read = read_for_decision(run_folder, draft_name)
    check = read[0]
    if not isinstance(check, dict) or not is_out_of_date(check):
        return None
    if approval_problems(run_folder, inputs_folder, config_folder, draft_name, read=read):
        return None
    behind = check.get("out_of_date") or {}
    findings, new_items = len(behind.get("findings") or []), len(behind.get("new_items") or [])
    counted = [words for words in ("%d other finding%s" % (findings, "" if findings == 1 else "s") if findings else "",
                                   "%d new item%s" % (new_items, "" if new_items == 1 else "s") if new_items else "") if words]
    return ("%s %s out of date, because %s. Code found no tie to this draft (owner, names, figures, rows), so it can be decided. "
            "It did not judge the words: read it in full." % (
                join_words(counted).capitalize(), "is" if findings + new_items == 1 else "are", what_moved(behind)))


def out_of_date_detail(run_folder, config_folder, draft_name):
    """The long form of why a draft is held as out of date, one sentence for each thing it carries: [] when it is not held for that."""
    check, data = read_for_decision(run_folder, draft_name)
    if not isinstance(check, dict) or not is_out_of_date(check):
        return []
    return [tie_detail(tie) for tie in out_of_date_in(check, run_folder, config_folder, draft_name, data)[0]]


def out_of_date_record(check):
    """What an approval keeps when it is made while the number check is out of date: the settings that moved, in words, and the
    items that were out of date. None when the check is not out of date."""
    if not isinstance(check, dict) or not is_out_of_date(check):
        return None
    behind = check.get("out_of_date") if isinstance(check.get("out_of_date"), dict) else {}
    items = [item_id for entry in behind.get("findings") or [] if isinstance(entry, dict) for item_id in entry.get("item_ids") or []]
    return {"settings": [str(words) for words in behind.get("settings") or []],
            "items": list(dict.fromkeys(str(item_id) for item_id in items + list(behind.get("new_items") or [])))}


# ---- the gate --------------------------------------------------------------------------------------------------
def read_for_decision(run_folder, draft_name):
    """(the cite check on record, the draft's bytes): what one decision is about, each read once. Either is None when it cannot be
    read. The gate's answer, the names it looks for in the draft and the digest that goes on the record are all of these."""
    run_folder = Path(run_folder)
    try:
        data = (run_folder / "drafts" / draft_name).read_bytes()
    except OSError:
        data = None
    return read_json(run_folder / "citation_check.json"), data


def approval_problems(run_folder, inputs_folder, config_folder, draft_name, scenario=None, read=None, text=None):
    """Why this draft cannot be approved now, in plain sentences. An empty list means it can. `read` is what read_for_decision
    gave when the caller goes on to record a decision; without it the check and the draft are read here, once.

    A number check that is out of date holds only the drafts that carry something out of date (out_of_date_in), and every draft
    when that cannot be told. Every other reason holds as it always did: a failed check holds every draft, and so does a file
    changed since the check.

    `text` is the person's own version when they changed the draft's words (premarket/review/edited.py): it is held to the same
    checks of a draft's text as the agent's draft, the out-of-date ties here and the cite check's number rule, and only once
    everything else lets the agent's draft through, so the version is checked against the sources the check vouched for."""
    run_folder = Path(run_folder)
    day = scenario or run_folder.name
    rerun = "Run `python3 -m premarket cite %s` again." % day
    check, data = read if read is not None else read_for_decision(run_folder, draft_name)
    if not isinstance(check, dict):
        return ["There is no cite check on record. Run `python3 -m premarket cite %s` first." % day]
    versions = [(data, "")] + ([(text.encode("utf-8"), "Your version: ")] if edited.is_edit(text, data) else [])
    problems = []
    if is_out_of_date(check):
        behind = check.get("out_of_date") if isinstance(check.get("out_of_date"), dict) else {}
        for version, whose in versions:
            ties, untold = out_of_date_in(check, run_folder, config_folder, draft_name, version)
            if untold:
                problems.append(whose + "The findings are out of date, and it cannot be told which draft they belong to, so every draft "
                                "is held: %s. %s" % (untold, behind.get("sentence") or "They were written under other settings. "
                                                                                       "Run the agent again."))
            elif ties:
                problems.append(whose + held_sentence(ties, what_moved(behind)))
    elif check.get("ok") is not True:
        count = len(check.get("failures") or [])
        problems.append("The last cite check failed with %s. Fix them, then %s" % (plural(count, "problem"), rerun[0].lower() + rerun[1:]))
    prints = check.get("fingerprints")
    if not isinstance(prints, dict):
        problems.append("The cite check on record does not say which files it looked at. " + rerun)
    else:
        changed = []
        if prints.get("findings") != file_digest(run_folder / "findings.json"):
            changed.append("the findings")
        if (prints.get("drafts") or {}).get(draft_name) != (hashlib.sha256(data).hexdigest() if data is not None else None):
            changed.append("this draft")
        if prints.get("inputs") != folder_digest(inputs_folder):
            changed.append("the input files")
        if prints.get("config") != config_digest(config_folder):
            changed.append("the config")
        if changed:
            problems.append("%s changed after the last cite check. %s" % (join_words(changed).capitalize(), rerun))
    waiting, refused = [], []
    for entry in explained(run_folder, check):
        confirmation = entry["confirmation"]
        if confirmation and confirmation["current"] and confirmation["decision"] == "confirmed":
            continue
        (refused if confirmation and confirmation["current"] and confirmation["decision"] == "refused"
         else waiting).append(entry["item_id"])
    if waiting:
        problems.append("The agent explained away %s. A person confirms %s first." % (
            join_words(waiting), "it" if len(waiting) == 1 else "each one"))
    if refused:
        problems.append("A person refused the agent's explanation of %s. The agent must report %s with the engine's "
                        "state, then the cite check runs again." % (join_words(refused), "it" if len(refused) == 1 else "them"))
    if not problems and len(versions) > 1:
        problems += edited.number_problems(run_folder, inputs_folder, config_folder, draft_name, text, day)
    return problems


def join_words(words):
    words = list(words)
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]
