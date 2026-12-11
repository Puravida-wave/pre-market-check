"""Step 11, cite: check the agent's findings.json against the inputs and the engine.

The agent may explain a discrepancy. It may not erase one. Rules:
  0. every finding fits the format of the skill it is routed to (premarket/skills/skills.py, premarket/core/schema.py): the fields, their
     kinds, the check the skill handles, the citations' shape. A finding that does not fit is a technical failure: it is listed
     in technical_failures and the check fails. It is never a pass, whatever else is true of it;
  1. every finding and every reviewed entry has at least one citation, and every citation resolves;
  2. every finding state is one of the seven;
  3. an item the engine marked discrepancy, missing_evidence or technical_failure may only be
     reported with the most severe engine state among the items of its finding (a thread may
     cover items in different states), or as known_explanation with an explanation, two distinct
     citations, and at least one of them a row from that item's own engine evidence. Every such
     downgrade is listed in citation_check.json (explained_by_agent) for a person to review;
  4. every item that needs attention (those three states, or needs_agent_review) is covered;
  5. every finding has an owner from config/routing.json, and a recheck unless its state is completed.
     The owner is the one the table gives: the engine's route stands, and a route the agent chose is
     listed (routed_by_agent) for a person to review;
  6. every number in a finding's observed and facts is in that finding's own engine evidence, its own
     citations, the day's facts (date, markets, totals) or a file:line the text points at. A draft is held
     to the findings of its owner. The agent copies numbers. It never works one out: a ratio, a percentage,
     a difference or a time gap it calculated fails. Times and dates must appear as written. Backticks hide
     nothing. Only a file reference, a short list number or "check 3", and the digits of a name (ENG-003) are
     not read as figures (premarket/core/numbers.py). A small number can still pass by coincidence, so a person
     reads the draft before approving it;
  7. findings written under other settings are out of date, not wrong, and only where the engine itself says so. findings.json
     records the settings fingerprint of the evidence the agent read (`settings_fingerprint`, copied from evidence.json), but that is a
     claim: it is believed only when the engine kept the settings it names (premarket/pipeline/staleness.py), those settings give the same
     fingerprint back, and the engine was judging the day under them when findings.json was last written (or the file is the saved
     run's own bytes). The check then judges the day again under them and sets that day beside today's. A finding is out of date when the
     engine's own state or owner for an item it is about differs between the two days and the finding was right under the old one; an item
     that needs a finding now and did not under the old settings, and a reviewed entry the settings made untrue, are out of date too. Anything
     else that is wrong (an erased discrepancy, a finding left out, a wrong owner on an item the setting does not touch) is a failure, as it
     is when the claim is not believed. This is a third result beside pass and fail (`status` in citation_check.json).
     Every other rule still runs, and a number that is not in its row still fails. For each thing out of date the check records what ties
     it to a draft, from the engine's own evidence: the owners, the rows and the names of its items (premarket/review/gate.py reads them);
  8. every finding has a finding_id of its own, and every draft is named for its owner, `<owner>.md`, with the owner written exactly as
     config/routing.json writes it. A name used twice, a name this check makes up for an entry with none, and a draft named for nobody
     are failures: what the check says about one finding or one draft must not be read as said about another.

findings.json and each draft are read once, as bytes. Those bytes are checked and those same bytes are fingerprinted, so text written
while the check runs is never covered by it.

The engine evidence used here is always rebuilt from inputs/ on every call. An old or edited
runs/<scenario>/evidence.json is never trusted.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

from premarket.agent import stage as agent_stage
from premarket.review import drafts as draft_parts
from premarket.review import saved
from premarket.skills import skills
from premarket.pipeline import staleness
from premarket.core import schema as jsonschema
from premarket.core.atomic import parse_json
from premarket.core.csvio import BadCell, MissingInput, read_table
from premarket.review.gate import fingerprints, read_agent_files, words_of
from premarket.core.numbers import known_numbers, unverified_numbers
from premarket.pipeline.runner import REPO_ROOT, build_evidence, fresh_evidence, load_routing, recorded_at, scenario_problem
from premarket.core.states import ALL_STATES, COMPLETED, KNOWN_EXPLANATION, MUST_EXPLAIN_STATES, worst
from premarket.core.textutil import plural


# ---- citations -----------------------------------------------------------
def words(text):
    """Lower case, whitespace collapsed."""
    return re.sub(r"\s+", " ", str(text)).strip().lower()


MIN_QUOTE_CHARACTERS = 12  # a context quote shorter than this proves nothing


def as_number(text):
    try:
        return float(text)
    except ValueError:
        return None


def looks_like_identifier(text):
    """'00012345' or '0071': leading zero, digits only. Never compare these as numbers."""
    return len(text) > 1 and text.isdigit() and text.startswith("0")


def same_value(cited, cell):
    cited = "" if cited is None else str(cited).strip()
    cell = cell.strip()
    if cited == cell:
        return True
    if looks_like_identifier(cited) or looks_like_identifier(cell):
        return False
    a, b = as_number(cited), as_number(cell)
    return a is not None and b is not None and a == b


def whole_line(citation):
    """The cited line as an int (1 or more), or None when it is not a whole number."""
    line = citation.get("line")
    if isinstance(line, str) and line.strip().isdigit():
        line = int(line)
    if not isinstance(line, int) or isinstance(line, bool) or line < 1:
        return None
    return line


class CitationChecker:
    def __init__(self, folder, scenario):
        self.folder = Path(folder)
        self.scenario = scenario
        self._tables = {}
        self._texts = {}
        self.checked = 0
        self.passed = 0

    def check(self, citation):
        """Return None when the citation resolves, otherwise a sentence saying why not."""
        self.checked += 1
        problem = self._resolve(citation)
        if problem is None:
            self.passed += 1
        return problem

    def source_of(self, citation):
        """The whole row or line a citation points at, when it resolves; otherwise ''. Not counted as a check."""
        if not isinstance(citation, dict) or self._resolve(citation) is not None:
            return ""
        return self.text_at(citation["file"], whole_line(citation))

    def text_at(self, name, line):
        """The text of a row of a CSV or a line of a context file in this scenario, or '' when there is none."""
        path = self._path(name) if isinstance(name, str) and name else None
        if path is None or not path.is_file() or not isinstance(line, int) or line < 1:
            return ""
        if name.lower().endswith(".csv"):
            if path not in self._tables:
                try:
                    self._tables[path] = read_table(path)
                except (BadCell, MissingInput):
                    return ""
            row = next((r for r in self._tables[path] if r.line == line), None)
            return " ".join(str(value) for value in row.raw.values()) if row is not None else ""
        if (self.folder / "context").resolve() not in path.parents:
            return ""
        if path not in self._texts:
            self._texts[path] = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
        lines = self._texts[path]
        return lines[line - 1] if line <= len(lines) else ""

    def _path(self, name):
        path = (self.folder / self.canonical(name)).resolve()
        if self.folder.resolve() not in path.parents:
            return None
        return path

    def canonical(self, name):
        """The file name the way the engine writes it: 'inputs/<scenario>/x.csv' becomes 'x.csv'."""
        text = name.replace("\\", "/")
        for prefix in ("inputs/%s/" % self.scenario, "%s/" % self.scenario, "./"):
            if text.startswith(prefix):
                text = text[len(prefix):]
        return text

    def _resolve(self, citation):
        if not isinstance(citation, dict):
            return "a citation must be an object with file and line"
        name = citation.get("file")
        if not isinstance(name, str) or not name:
            return "citation has no file"
        path = self._path(name)
        if path is None:
            return "%s is outside the scenario folder" % name
        if not path.is_file():
            return "file %s does not exist in inputs/%s/" % (name, self.scenario)
        line = whole_line(citation)
        if line is None:
            return "%s: line must be a whole number of 1 or more" % name
        if name.lower().endswith(".csv"):
            # A CSV is always cited by field and value. A quote never stands in for the cell.
            return self._check_cell(name, path, line, citation)
        if (self.folder / "context").resolve() not in path.parents:
            return "%s: only CSV files and files under context/ can be cited" % name
        return self._check_quote(name, path, line, citation.get("quote"))

    def _check_quote(self, name, path, line, quote):
        if not isinstance(quote, str) or not quote.strip():
            return "%s:%d has no quote" % (name, line)
        if len(words(quote)) < MIN_QUOTE_CHARACTERS:
            return "%s:%d quote is too short: it needs at least %d characters" % (name, line, MIN_QUOTE_CHARACTERS)
        if path not in self._texts:
            self._texts[path] = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
        lines = self._texts[path]
        if line > len(lines):
            return "%s has only %d lines, no line %d" % (name, len(lines), line)
        if words(quote) not in words(lines[line - 1]):
            return "%s:%d does not contain the quote %r (line says %r)" % (
                name, line, quote, lines[line - 1].strip())
        return None

    def _check_cell(self, name, path, line, citation):
        field = citation.get("field")
        if not isinstance(field, str) or not field:
            return "%s:%d has no field" % (name, line)
        if "value" not in citation:
            return "%s:%d field %s has no value" % (name, line, field)
        if path not in self._tables:
            try:
                self._tables[path] = read_table(path)
            except (BadCell, MissingInput) as problem:
                return "%s cannot be read: %s" % (name, problem)
        table = self._tables[path]
        if line == 1:
            return "%s:1 is the header line: cite a data row" % name
        row = next((r for r in table if r.line == line), None)
        if row is None:
            return "%s has no data row at line %d" % (name, line)
        if field not in table.header:
            return "%s has no column %s" % (name, field)
        cell = row.raw[field]
        if not same_value(citation["value"], cell):
            return "%s:%d field %s is %r, the citation says %r" % (name, line, field, cell, citation["value"])
        return None


# ---- numbers (rule 6) ----------------------------------------------------
REFERENCE = re.compile(r"((?:context/)?[\w.\-]+\.(?:csv|md|txt)):(\d+)")


def check_numbers(findings, drafts, evidence, items, checker, fail, reviewed=()):
    """Rule 6. Returns (texts checked, numbers that failed).

    A finding's numbers may come from its own items, its own citations, the day itself (date, markets, totals)
    and any file:line the text points at. A draft's may come from the findings of its owner (the file name). The words the board shows
    beside an item are read too: a finding's title and next_action, and a reviewed entry's verdict."""
    day = json.dumps({k: v for k, v in evidence.items() if k not in ("checks", "threads")}, ensure_ascii=False)

    def sources_of(finding):
        ids = finding.get("item_ids") if isinstance(finding.get("item_ids"), list) else []
        citations = finding.get("citations") if isinstance(finding.get("citations"), list) else []
        return ([json.dumps(items[i], ensure_ascii=False) for i in ids if isinstance(i, str) and i in items]
                + [checker.source_of(c) for c in citations])

    def pointed_at(text):
        return [checker.text_at(name, int(line)) for name, line in REFERENCE.findall(str(text))]

    texts, by_owner = [], {}
    for position, finding in enumerate(findings, start=1):
        if not isinstance(finding, dict):
            continue
        name = str(finding.get("finding_id") or "finding #%d" % position)
        own = sources_of(finding)
        by_owner.setdefault(str(finding.get("owner") or "").strip(), []).extend(own)
        facts = finding.get("facts") if isinstance(finding.get("facts"), list) else []
        if isinstance(finding.get("observed"), str):
            texts.append(("%s observed" % name, finding["observed"], own))
        texts += [("%s fact %d" % (name, n), fact, own) for n, fact in enumerate(facts, start=1) if isinstance(fact, str)]
        for key, label in (("title", "title"), ("next_action", "next action")):      # what the board shows beside the item
            if isinstance(finding.get(key), str):
                texts.append(("%s %s" % (name, label), finding[key], own))
    for position, entry in enumerate(reviewed, start=1):
        if isinstance(entry, dict) and isinstance(entry.get("verdict"), str):
            item_id = entry.get("item_id")
            citations = entry.get("citations") if isinstance(entry.get("citations"), list) else []
            own = ([json.dumps(items[item_id], ensure_ascii=False)] if isinstance(item_id, str) and item_id in items else []) + [
                checker.source_of(c) for c in citations]
            texts.append(("reviewed %s verdict" % (item_id or "#%d" % position), entry["verdict"], own))
    for name, text in sorted((drafts or {}).items()):
        texts.append(("drafts/%s" % name, text, by_owner.get(name[:-3] if name.endswith(".md") else name, [])))
    failed = 0
    for where, text, own in texts:
        source_text = "\n".join([day] + own + pointed_at(text))
        for written, words_around in unverified_numbers(text, known_numbers(source_text), source_text):
            failed += 1
            fail(6, where, "%s (\"...%s...\") is not in this finding's evidence, its citations or a file:line it "
                           "points at. Copy numbers from there. Never work one out." % (written, words_around))
    return len(texts), failed


# ---- the six rules -------------------------------------------------------
def differs(item, earlier):
    """True when the engine's state or owner for an item is not what it was under the earlier settings (or it had no such item)."""
    return earlier is None or (item["state"], item.get("owner")) != (earlier["state"], earlier.get("owner"))


MADE_UP_NAME = re.compile(r"finding #\d+|reviewed .*", re.DOTALL)     # the names this check gives to an entry with no id of its own


def needs_a_finding(item):
    return item is not None and (item["state"] in MUST_EXPLAIN_STATES or bool(item.get("needs_agent_review")))


def check_findings(document, evidence, folder, scenario, owners=None, routes=None, drafts=None, library=None, earlier=None):
    """Return the full result dict. Does not print or write anything.

    owners: the names allowed in a finding's owner (from config/routing.json). None skips that test.
    routes: {route key: owner} from config/routing.json. With it, the owner of every finding must be the
            one the table gives: the engine's route stands, and a route the agent chose is listed for a person.
    drafts: {file name: text} of runs/<day>/drafts/. Their numbers are checked with the findings' (rule 6).
    library: the skills' schemas (skills.load_library). With it, every finding is held to its skill's format, and a draft that
            does not follow the escalation-draft format is listed in draft_format (a note for a person, not a failure).
    earlier: the day as the engine judged it under the settings the findings were written under (staleness.Earlier), or None when those
            settings are not on record, do not give the fingerprint back, or are today's. With it, a finding may be out of date; without it,
            every rule is a failure."""
    failures = []
    routed = []
    technical = []
    recorded = document.get("settings_fingerprint") if isinstance(document, dict) else None
    now = evidence.get("settings_fingerprint")
    before = earlier.items if earlier is not None else None
    behind = []      # what is out of date: the entry itself, its name and why
    names = set()
    if routes is not None and owners is None:
        owners = set(routes.values())
    checker = CitationChecker(folder, scenario)

    def fail(rule, where, message):
        failures.append({"rule": rule, "where": where, "message": message})

    items = {item["item_id"]: item for check in evidence["checks"] for item in check["items"]}
    findings = document.get("findings") if isinstance(document, dict) else None
    reviewed = document.get("reviewed", []) if isinstance(document, dict) else []
    if not isinstance(findings, list):
        fail("structure", "findings.json", "top level must be an object with a 'findings' list")
        findings = []
    if not isinstance(reviewed, list):
        fail("structure", "findings.json", "'reviewed' must be a list")
        reviewed = []
    if isinstance(document, dict) and document.get("scenario") not in (None, scenario):
        fail("structure", "findings.json", "scenario is %r, expected %r" % (document.get("scenario"), scenario))

    if library is not None and isinstance(document, dict):
        for problem in jsonschema.validate(dict(document, findings=[]), library.chief):
            fail("format", "findings.json", problem)

    covered = set()
    for position, finding in enumerate(findings, start=1):
        if not isinstance(finding, dict):
            fail("structure", "finding #%d" % position, "a finding must be an object")
            continue
        name = str(finding.get("finding_id") or "finding #%d" % position)
        if finding.get("finding_id") and MADE_UP_NAME.fullmatch(name):
            fail("structure", name, "this finding_id reads like a name the check gives to an entry that has none. Give the finding "
                                    "an id of its own.")
        elif "".join(words_of(name)) in names:
            fail("structure", name, "this finding_id is used by more than one finding, or differs from another only in its case, "
                                    "spacing or a letter that reads the same. Give each finding an id of its own, so that what the "
                                    "check says about one is never read as said about another.")
        names.add("".join(words_of(name)))
        problems = skills.finding_problems(finding, library) if library is not None else []
        for problem in problems:
            fail("format", name, problem)
        if problems:
            technical.append({"finding_id": name, "state": "technical_failure", "skill": finding.get("skill"), "problems": problems})
        pending = []        # what the rules about the engine's state and owner find against today's day
        check_one_finding(finding, name, items, checker, fail, owners, routes, routed, lambda rule, where, message: pending.append((rule, where, message)))
        reasons = out_of_date_reasons(finding, name, items, before, pending, owners, routes, checker)
        if reasons:
            behind.append({"finding_id": name, "written_for": finding.get("owner"), "problems": reasons, "entry": finding,
                           "item_ids": [i for i in finding.get("item_ids") or [] if isinstance(i, str)]})
        else:
            for rule, where, message in pending:
                fail(rule, where, message)
        if isinstance(finding.get("item_ids"), list):
            covered.update(finding["item_ids"])

    for position, entry in enumerate(reviewed, start=1):
        if not isinstance(entry, dict):
            fail("structure", "reviewed #%d" % position, "a reviewed entry must be an object")
            continue
        item_id = entry.get("item_id")
        name = "reviewed %s" % (item_id or "#%d" % position)
        if item_id not in items:
            fail("item_ids", name, "item_id %r is not in the evidence sheet" % (item_id,))
        elif items[item_id]["state"] in MUST_EXPLAIN_STATES:
            # A reviewed entry says "I looked and it is in order". That is never true of these states, unless the settings made it so.
            message = "engine state is %s: this item needs a finding, a reviewed entry cannot close it" % items[item_id]["state"]
            if before is not None and not needs_a_finding(before.get(item_id)):
                behind.append({"finding_id": name, "written_for": None, "entry": entry, "item_ids": [item_id], "problems": [
                    "the engine says %s is %s now, and was in order under the settings this was written under" % (
                        item_id, items[item_id]["state"].replace("_", " "))]})
            else:
                fail(3, name, message)
        else:
            covered.add(item_id)
        if not str(entry.get("verdict") or "").strip():
            fail("structure", name, "no verdict")
        check_citations(entry.get("citations"), name, checker, fail)

    explained = explained_by_agent(findings, items)
    required = [item_id for item_id, item in items.items()
                if item["state"] in MUST_EXPLAIN_STATES or item["needs_agent_review"]]
    uncovered = [item_id for item_id in required if item_id not in covered]
    new_items = []
    for item_id in uncovered:
        item = items[item_id]
        reason = item["state"] if item["state"] in MUST_EXPLAIN_STATES else "needs agent review"
        if before is not None and not needs_a_finding(before.get(item_id)):
            new_items.append(item_id)       # the settings made it matter: the agent had no reason to cover it
        else:
            fail(4, item_id, "not covered by any finding or reviewed entry (%s)" % reason)
    if owners is not None:
        for name in sorted(drafts or {}):
            if not (name.endswith(".md") and name[:-3] in owners):
                fail("structure", "drafts/%s" % name, "this draft is not named for an owner%s. A draft is <owner>.md, with the owner "
                     "written exactly as config/routing.json writes it: %s." % (
                         "" if name.isascii() else " (its name reads %s)" % ascii(name), ", ".join(sorted(owners))))
    out_of_date = (out_of_date_result(recorded, now, behind, new_items, earlier.moved, items, before, findings)
                   if earlier is not None and (behind or new_items) else None)
    texts_checked, numbers_failed = check_numbers(findings, drafts, evidence, items, checker, fail, reviewed)

    return {
        "scenario": scenario,
        "ok": not failures and out_of_date is None,
        "status": "fail" if failures else "out_of_date" if out_of_date is not None else "pass",
        "out_of_date": out_of_date,
        "counts": {
            "findings": len(findings),
            "reviewed": len(reviewed),
            "citations_checked": checker.checked,
            "citations_resolved": checker.passed,
            "items_requiring_coverage": len(required),
            "items_uncovered": len(uncovered),
            "explained_by_agent": len(explained),
            "routed_by_agent": len(routed),
            "texts_with_numbers_checked": texts_checked,
            "numbers_not_in_sources": numbers_failed,
            "findings_not_in_format": len(technical),
            "findings_out_of_date": len(out_of_date["findings"]) if out_of_date else 0,
        },
        "uncovered_items": uncovered,
        "explained_by_agent": explained,
        "routed_by_agent": routed,
        "technical_failures": technical,
        "draft_format": draft_format(drafts, library),
        "failures": failures,
    }


def out_of_date_reasons(finding, name, items, before, pending, owners, routes, checker):
    """Why a finding is out of date, one sentence for each item the settings changed, or [] when it is not.

    It is out of date only when the engine's state or owner for an item it is about is not what it was under the earlier settings, and
    the finding was right under them: what the rules found against today's day (`pending`) is not found against that day either. A
    finding that is wrong under both days is wrong, whatever moved. With nothing found against today's day, a finding about an item
    the settings changed is out of date all the same: it says what the engine said before."""
    if before is None:
        return []
    ids = [item_id for item_id in (finding.get("item_ids") if isinstance(finding.get("item_ids"), list) else []) if item_id in items]
    changed = [item_id for item_id in ids if differs(items[item_id], before.get(item_id))]
    if not changed:
        return []
    if pending:
        found = []
        check_one_finding(finding, name, before, CitationChecker(checker.folder, checker.scenario), lambda *words: None, owners, routes, [],
                          lambda rule, where, message: found.append(message))
        if found:
            return []
    return [changed_words(item_id, items[item_id], before.get(item_id)) for item_id in changed]


def changed_words(item_id, item, earlier):
    """'3:J.P. Morgan was missing evidence when the findings were written and is a discrepancy now.'"""
    now = item["state"].replace("_", " ")
    if earlier is None:
        return "the engine has %s now (%s) and had nothing for it when the findings were written" % (item_id, now)
    if earlier["state"] == item["state"]:
        return "the engine gave %s to %s when the findings were written and gives it to %s now" % (item_id, earlier.get("owner"), item.get("owner"))
    return "the engine said %s was %s when the findings were written and says %s now" % (item_id, earlier["state"].replace("_", " "), now)


def owners_of(item_ids, written_owner, items, before):
    """The owners an out-of-date entry touches, each once: the one it was written for, and the engine's own owner, now and under the
    earlier settings, of every item of it whose state or owner the settings changed. The owner the agents wrote is their choice; the
    engine's is not, so the engine's owner is always there."""
    names = [written_owner]
    for item_id in item_ids:
        now, was = items.get(item_id), (before or {}).get(item_id)
        if now is None or differs(now, was):
            names += [(now or {}).get("owner"), (was or {}).get("owner")]
    return sorted({name.strip() for name in names if isinstance(name, str) and name.strip()})


def links_of(item_ids, written_owner, items, before, findings, own=None):
    """What ties an out-of-date entry to a draft: its owners (owners_of), and from the engine's own evidence of its items, now and
    under the earlier settings, the rows ({file, line}), the figures those rows hold and the names (the bank, the security, the
    alert). `cited_by` is the owners of the other findings that cite one of those rows: a figure from such a row passes the number
    check in their drafts. The approval gate holds a draft of one of the owners, a draft that cites one of the rows, quotes one of
    the figures or holds one of the names (premarket/review/gate.py)."""
    rows, figures, values = [], [], []
    for item_id in item_ids:
        for item in (items.get(item_id), (before or {}).get(item_id)):
            for ref in (item or {}).get("evidence") or []:
                row = {"file": ref.get("file"), "line": ref.get("line")} if isinstance(ref, dict) else {}
                if not isinstance(row.get("file"), str) or not isinstance(row.get("line"), int):
                    continue
                if row not in rows:
                    rows.append(row)
                cells = ref.get("fields") if isinstance(ref.get("fields"), dict) else {}
                for cell in cells.values():
                    if isinstance(cell, str) and PLAIN_NUMBER.fullmatch(cell.strip()) and cell.strip() not in figures:
                        figures.append(cell.strip())
            value = ((item or {}).get("scope") or {}).get("value")
            if isinstance(value, str) and value.strip() and value not in values:
                values.append(value)
    cited_by = sorted({finding["owner"].strip() for finding in findings
                       if isinstance(finding, dict) and finding is not own and isinstance(finding.get("owner"), str)
                       and finding["owner"].strip() and any(row_of(citation) in rows for citation in finding.get("citations") or [])})
    return {"owners": owners_of(item_ids, written_owner, items, before), "cited_by": cited_by, "rows": rows, "figures": figures,
            "values": values}


PLAIN_NUMBER = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?")     # a cell that is a figure: 76500000, 231.87


def row_of(citation):
    """{file, line} of a citation, the file by its name alone, or None when it does not say a file and a line."""
    if not isinstance(citation, dict) or not isinstance(citation.get("file"), str) or whole_line(citation) is None:
        return None
    return {"file": citation["file"].rsplit("/", 1)[-1], "line": whole_line(citation)}


def out_of_date_result(recorded, now, behind, new_items, moved, items, before, findings):
    """The third result: what is out of date, and one plain sentence for it. `behind` lists the entries that are out of date, each with
    its own item ids and why; `moved` is what changed in the settings, in words. Every entry and every new item carries what ties it to
    a draft (links_of), so the approval gate can hold the drafts that carry something out of date and no other."""
    listed = [dict({"finding_id": entry["finding_id"], "written_for": entry["written_for"], "item_ids": entry["item_ids"]},
                   **links_of(entry["item_ids"], entry["written_for"], items, before, findings, entry["entry"]),
                   problems=entry["problems"]) for entry in behind]
    what = "; ".join(moved) if moved else "other settings"
    count = len(listed) + len(new_items)
    sentence = ("The findings were written under other settings (%s), so %d item%s no longer match%s the checks. Run the agent again."
                % (what, count, "" if count == 1 else "s", "es" if count == 1 else ""))
    return {"sentence": sentence, "settings": list(moved or []), "findings_fingerprint": recorded, "now_fingerprint": now,
            "findings": listed, "new_items": new_items,
            "new_item_links": {item_id: links_of([item_id], None, items, before, findings) for item_id in new_items}}


def draft_format(drafts, library):
    """[{draft, problems}] for each draft that does not follow the escalation-draft format. [] when all do, or without a library."""
    if library is None:
        return []
    found = []
    for name, text in sorted((drafts or {}).items()):
        parts = draft_parts.parse_draft(text, name[:-3] if name.endswith(".md") else name)
        problems = jsonschema.validate(parts, library.drafter, ("draft",))
        if problems:
            found.append({"draft": name, "problems": problems})
    return found


def explained_by_agent(findings, items):
    """Every engine discrepancy / missing_evidence / technical_failure that a finding calls known_explanation.

    These are downgrades made by the agent, not by the engine. Each one is listed so that a person
    reviews it: a valid-looking citation can still be a planted line in a context file."""
    listed = []
    for finding in findings:
        if not isinstance(finding, dict) or finding.get("state") != KNOWN_EXPLANATION:
            continue
        item_ids = finding.get("item_ids") if isinstance(finding.get("item_ids"), list) else []
        citations = finding.get("citations") if isinstance(finding.get("citations"), list) else []
        for item_id in item_ids:
            item = items.get(item_id)
            if item is not None and item["state"] in MUST_EXPLAIN_STATES:
                listed.append({"item_id": item_id, "engine_state": item["state"],
                               "finding_id": finding.get("finding_id"),
                               "explanation": str(finding.get("explanation") or "").strip(), "citations": citations})
    return listed


def check_citations(citations, where, checker, fail):
    if not isinstance(citations, list) or not citations:
        fail(1, where, "no citations")
        return 0
    for number, citation in enumerate(citations, start=1):
        problem = checker.check(citation)
        if problem:
            fail(1, where, "citation %d: %s" % (number, problem))
    return len(citations)


def citation_key(citation, checker):
    """What makes two citations different: file+line+field for a CSV cell, file+line+quote for a context line."""
    if not isinstance(citation, dict) or not isinstance(citation.get("file"), str):
        return None
    line = whole_line(citation)
    name = checker.canonical(citation["file"])
    if name.lower().endswith(".csv"):
        return (name, line, str(citation.get("field")))
    return (name, line, words(citation.get("quote") or ""))


def explanation_problems(finding, item, explanation, checker):
    """Why a known_explanation does not meet rule 3 (an empty list means it does)."""
    citations = finding.get("citations") if isinstance(finding.get("citations"), list) else []
    keys = {citation_key(c, checker) for c in citations} - {None}
    problems = []
    if not explanation:
        problems.append("needs a non-empty explanation")
    if len(keys) < 2:
        problems.append("needs two distinct citations (different file, line and field, or quote)")
    own_rows = {(ref["file"], ref["line"]) for ref in item["evidence"]}
    if not any((key[0], key[1]) in own_rows for key in keys):
        problems.append("needs at least one citation that is a row of this item's own engine evidence (%s)" % (
            ", ".join("%s:%s" % row for row in sorted(own_rows)) or "it has none"))
    return problems


def check_owner(finding, name, known, owner, fail, routes, routed, soft=None):
    """Rule 5, the routing part: a table picks the owner, not the model.

    If the engine gave any of the finding's items a route, that route's owner stands. If it gave none, the
    owner is the default one the engine put on the items, unless the finding names a `route` from the table;
    then the owner is that route's, and the choice is listed for a person to review."""
    by_engine = [item for item in known if item.get("route_hint")]
    if by_engine:
        allowed = sorted({item["owner"] for item in by_engine})
        if owner not in allowed:
            (soft or fail)(5, name, "owner is %r, but the routing table gives %s to %s. The engine chose that route, so the "
                          "table's owner counts: write that owner here, or give this case its own route in "
                          "config/routing.json" % (owner, ", ".join(item["item_id"] for item in by_engine), " or ".join(allowed)))
        return
    route = finding.get("route")
    if route in (None, ""):
        allowed = sorted({item["owner"] for item in known})
        if allowed and owner not in allowed:
            (soft or fail)(5, name, "owner is %r, but the engine gave these items to %s. To send the finding elsewhere, put a "
                          "route key from config/routing.json in `route`" % (owner, " or ".join(allowed)))
    elif route not in routes:
        fail(5, name, "route %r is not a key of routes in config/routing.json" % (route,))
    elif routes[route] != owner:
        fail(5, name, "route %r belongs to %r in config/routing.json, not to %r" % (route, routes[route], owner))
    else:
        routed.append({"finding_id": finding.get("finding_id"), "route": route, "owner": owner,
                       "item_ids": [item["item_id"] for item in known]})


def check_one_finding(finding, name, items, checker, fail, owners=None, routes=None, routed=None, soft=None):
    check_citations(finding.get("citations"), name, checker, fail)
    state = finding.get("state")
    if state not in ALL_STATES:
        fail(2, name, "state %r is not one of the seven states" % (state,))
    item_ids = finding.get("item_ids")
    if not isinstance(item_ids, list) or not item_ids:
        fail("item_ids", name, "item_ids must be a non-empty list of engine item ids")
        item_ids = []
    explanation = str(finding.get("explanation") or "").strip()
    known = []
    for item_id in item_ids:
        if item_id in items:
            known.append(items[item_id])
        else:
            fail("item_ids", name, "item_id %r is not in the evidence sheet" % (item_id,))
    flagged = [item for item in known if item["state"] in MUST_EXPLAIN_STATES]
    if flagged and state in ALL_STATES:
        # A thread may cover items in different states. It must then report the most severe of them.
        most_severe = worst([item["state"] for item in known])
        if state == KNOWN_EXPLANATION:
            for item in flagged:  # an explanation is judged item by item
                for problem in explanation_problems(finding, item, explanation, checker):
                    (soft or fail)(3, name, "%s is %s in the engine; known_explanation %s" % (
                        item["item_id"], item["state"], problem))
        elif state != most_severe:
            (soft or fail)(3, name, "the engine's most severe state among these items is %s (%s) but the finding says %s: "
                          "a discrepancy may be explained, not erased" % (
                              most_severe, ", ".join("%s is %s" % (i["item_id"], i["state"]) for i in flagged), state))
    owner = str(finding.get("owner") or "").strip()
    if not owner:
        fail(5, name, "owner is empty")
    elif owners is not None and owner not in owners:
        fail(5, name, "owner %r is not in config/routing.json (one of: %s)" % (owner, ", ".join(sorted(owners))))
    elif routes is not None:
        check_owner(finding, name, known, owner, fail, routes, routed if routed is not None else [], soft)
    if state != COMPLETED and not str(finding.get("recheck") or "").strip():
        fail(5, name, "recheck is empty (needed unless the state is completed)")


# ---- command -------------------------------------------------------------
NO_LIBRARY = ("The skills' schemas are missing (.claude/skills/premarket-run/schema.json and .claude/skills/escalation-draft/"
              "schema.json), so no finding can be checked for its form. Get a fresh copy of the repository.")

def describe_citation(citation):
    if not isinstance(citation, dict):
        return repr(citation)
    where = "%s:%s" % (citation.get("file"), citation.get("line"))
    if "quote" in citation and "field" not in citation:
        return '%s "%s"' % (where, citation.get("quote"))
    return "%s %s=%s" % (where, citation.get("field"), citation.get("value"))


def render_report(result, findings_path, written):
    counts = result["counts"]
    explained = result.get("explained_by_agent", [])
    lines = ["Cite check: %s (%s)" % (result["scenario"], findings_path),
             "  findings %d, reviewed entries %d" % (counts["findings"], counts["reviewed"]),
             "  citations resolved %d of %d" % (counts["citations_resolved"], counts["citations_checked"]),
             "  items needing coverage %d, uncovered %d" % (
                 counts["items_requiring_coverage"], counts["items_uncovered"]),
             "  facts and drafts checked for numbers %d, numbers not found in the sources %d" % (
                 counts.get("texts_with_numbers_checked", 0), counts.get("numbers_not_in_sources", 0)),
             "  engine problems explained away by the agent: %d" % len(explained)]
    if result["failures"]:
        lines.append("")
        lines.append("Problems")
        for failure in result["failures"]:
            lines.append("  [rule %s] %s: %s" % (failure["rule"], failure["where"], failure["message"]))
    if explained:
        lines.append("")
        lines.append("Explained by the agent: a person confirms each one before any draft can be approved")
        for entry in explained:
            lines.append("  %s (engine said %s), finding %s" % (
                entry["item_id"], entry["engine_state"], entry["finding_id"]))
            for citation in entry["citations"]:
                lines.append("      %s" % describe_citation(citation))
    technical = result.get("technical_failures", [])
    if technical:
        lines.append("")
        lines.append("Findings that do not fit their skill's format: each is a technical failure, never a pass")
        for entry in technical:
            lines.append("  %s (%s)" % (entry["finding_id"], entry.get("skill") or "no skill"))
            lines.extend("      %s" % problem for problem in entry["problems"][:5])
    loose = result.get("draft_format", [])
    if loose:
        lines.append("")
        lines.append("Drafts that do not follow the escalation-draft format (a person reads each draft before it is approved)")
        for entry in loose:
            lines.append("  %s: %s" % (entry["draft"], entry["problems"][0]))
    routed = result.get("routed_by_agent", [])
    if routed:
        lines.append("")
        lines.append("Routes chosen by the agent: the table named the owner, the agent chose the route. Review each one")
        for entry in routed:
            lines.append("  finding %s: route %s, owner %s (%s)" % (
                entry["finding_id"], entry["route"], entry["owner"], ", ".join(entry["item_ids"])))
    behind = result.get("out_of_date")
    if behind:
        lines.append("")
        lines.append("Out of date: %s" % behind["sentence"])
        for entry in behind["findings"]:
            lines.append("  %s: %s" % (entry["finding_id"], entry["problems"][0]))
        if behind["new_items"]:
            lines.append("  not covered now: %s" % ", ".join(behind["new_items"]))
    lines.append("")
    if result.get("status") == "out_of_date":
        lines.append("Result: OUT OF DATE (not a failure: the rows and numbers hold, and the settings moved)")
    else:
        lines.append("Result: %s" % ("PASS" if result["ok"] else "FAIL (%s)" % plural(len(result["failures"]), "problem")))
    lines.append("Written: %s" % written)
    return "\n".join(lines)


def earlier_evidence(document, evidence, out_folder, scenario, args, findings, written_at):
    """The day as the engine judged it under the settings the findings were written under, as staleness.Earlier, or None.

    None when the findings record no fingerprint, or today's, or one the engine never kept; or when the settings it kept do not give
    that fingerprint back (so what is kept is not believed). The claim in findings.json alone never makes a finding out of date: the
    engine must have been judging the day under those settings when the file (`findings`, its bytes) was last written (`written_at`),
    or the file must be the saved run's own bytes. Findings written after the settings moved are held to today's day."""
    recorded = document.get("settings_fingerprint") if isinstance(document, dict) else None
    if not isinstance(recorded, str) or not recorded or recorded == evidence.get("settings_fingerprint"):
        return None
    values = staleness.read_settings(out_folder, recorded)
    if values is None or staleness.fingerprint_of(values) != recorded:
        return None
    root = Path(args.config).resolve().parent.parent
    if not ((written_at is not None and staleness.in_force(out_folder, written_at) == recorded)
            or staleness.is_the_saved_run(saved.folder_of(root, scenario), findings, recorded)):
        return None
    try:
        config, scratch = staleness.config_under(values, args.config)
    except (OSError, ValueError):
        return None
    try:
        before = build_evidence(scenario, args.data_dir, config, args.phase, recorded_at(args.out, scenario))
    except Exception:   # noqa: BLE001 - settings that cannot be judged again cannot be believed: the findings are held to today's day
        return None
    finally:
        shutil.rmtree(str(scratch), True)
    if before.get("settings_fingerprint") != recorded:
        return None
    return staleness.Earlier(before, staleness.changes(values, evidence.get("settings")))


def command_cite(args):
    scenario = args.scenario
    out_folder = Path(args.out) / scenario
    findings_path = out_folder / "findings.json"
    # Each file the agents write is read once, and what is read is what is checked and fingerprinted (premarket/review/gate.py).
    findings, draft_files = read_agent_files(out_folder)
    if findings is None:
        status = agent_stage.read_status(None, scenario, runs=args.out)
        if status is not None and status["state"] == agent_stage.OFF:
            print("The agent stage is switched off, so there are no findings to check. %s" % status["reason"])
            return 0
        print("The agent has not written findings yet: %s does not exist." % findings_path)
        return 2
    problem = scenario_problem(scenario, args.data_dir, args.config)
    if problem:
        print(problem, file=sys.stderr)
        return 2
    folder = Path(args.data_dir) / scenario
    library = skills.load_library(REPO_ROOT)         # the skills of the repo this code is in, whatever config a run is judged with
    try:
        written_at = findings_path.stat().st_mtime_ns    # taken after the read: a write in between only makes the file look newer
    except OSError:
        written_at = None
    looked_at = fingerprints(findings, draft_files, folder, Path(args.config).resolve().parent)     # before the engine reads the inputs
    # Rebuilt from inputs/ now, never the old evidence.json. Use the same --phase as the run, and the time it was given.
    evidence = fresh_evidence(scenario, args.data_dir, args.out, args.config, args.phase, recorded_at(args.out, scenario))
    routes = {key: route["owner"] for key, route in load_routing(args.config)["routes"].items()}
    drafts = {name: data.decode("utf-8", errors="replace") for name, data in draft_files.items()}
    try:
        document = parse_json(findings.decode("utf-8"))
    except ValueError as problem:
        result = {"scenario": scenario, "ok": False,
                  "counts": {"findings": 0, "reviewed": 0, "citations_checked": 0, "citations_resolved": 0,
                             "items_requiring_coverage": 0, "items_uncovered": 0, "explained_by_agent": 0,
                             "routed_by_agent": 0, "texts_with_numbers_checked": 0, "numbers_not_in_sources": 0,
                             "findings_not_in_format": 0},
                  "status": "fail", "out_of_date": None,
                  "uncovered_items": [], "explained_by_agent": [], "routed_by_agent": [], "technical_failures": [],
                  "draft_format": [],
                  "failures": [{"rule": "structure", "where": "findings.json",
                                "message": "not valid JSON: %s" % problem}]}
    else:
        result = check_findings(document, evidence, folder, scenario, routes=routes, drafts=drafts, library=library,
                                earlier=earlier_evidence(document, evidence, out_folder, scenario, args, findings, written_at))
        if library is None:
            result["failures"].append({"rule": "format", "where": "findings.json", "message": NO_LIBRARY})
            result["ok"] = False
    result["fingerprints"] = looked_at      # an approval is refused if any of it has changed since (premarket/review/gate.py)
    written = out_folder / "citation_check.json"
    written.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(render_report(result, findings_path, written))
    return 0 if result["ok"] else 1      # out of date is not a pass: a person looks, and the agent runs again
