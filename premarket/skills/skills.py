"""The skill library, as the engine reads it: what each skill's answer must look like, and which checks and files it owns.

A skill is a folder, `.claude/skills/<name>/`: SKILL.md (its fixed steps), schema.json (its answer, as JSON Schema), examples/ (approved
cases) and a test. Seven skills cover the kinds of finding the checks flag, and premarket-run is the Chief that routes each finding to
its skill and writes findings.json:

    alerts-triage            checks 0, 4, 5, 7, 10, 11   an alert, a feed, an engine or a market's hours
    position-break           checks 1, 2, 2b             closes and positions that disagree, and late manual trades
    borrow-followup          check 3                     requested against approved, and a blank that means no answer yet
    risk-instruction-trace   checks 6, 6b, 8             an instruction, its change record and the live setting
    forecast-staleness       checks 9, 12, 13, 14, 16    an alpha or a forecast that moved, went stale or is missing
    handover-reading         any check                   a documented cause in the handover or the release notes
    escalation-draft         (no check)                  one message per owner: facts with a source, guesses labelled

The schema carries three notes the engine reads (keys that start with "x-" are notes to a validator: premarket/core/schema.py):

    x-checks           the checks whose findings the skill handles, as the engine names them ("*" is any check)
    x-required-reads   the files, relative to inputs/<day>/, that a finding of the skill rests on: the path check fails a finding
                       when one of them was never opened in the run (premarket/review/path.py)

What the cite check does with them (premarket/review/verify.py): a finding is held to the format of premarket-run/schema.json (the whole
finding, with its owner) and to its own skill's schema (what the skill returns, without the fields only the Chief adds: CHIEF_FIELDS).
A finding that does not fit is a technical failure, never a pass. Nothing here reads a run: it reads the skills' own files.

A skill's version (`version_of`) is a sha256 over its SKILL.md, its schema.json and its examples/. It is the version `skill accept`
records (premarket/launch/skill_versions.py), and the one a run's record carries for each skill (premarket/agent/record.py).
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from premarket.core import schema as jsonschema
from premarket.core.atomic import read_json

FOLDER = ".claude/skills"
VERSION_PARTS = ("SKILL.md", "schema.json", "examples")      # what a skill's version is made of: two files and a folder
CHIEF = "premarket-run"
DRAFTER = "escalation-draft"
CHIEF_FIELDS = ("finding_id", "thread_id", "owner", "route")     # what only the Chief writes into a finding: a skill never does
ANY_CHECK = "*"
CHECK_ID = re.compile(r"[0-9]+[a-z]?")


@dataclass(frozen=True)
class Library:
    """The schemas of one repo folder: chief is findings.json's, skills maps each finding skill's name to its schema."""
    chief: dict
    skills: dict
    drafter: dict


def skill_folder(root, name):
    return Path(root) / FOLDER / name


def skill_names(root):
    """The skills of a repo folder, by name: the folders of .claude/skills/ that hold a SKILL.md, sorted. [] when there are none."""
    base = Path(root) / FOLDER
    if not base.is_dir():
        return []
    return sorted(folder.name for folder in base.iterdir() if (folder / "SKILL.md").is_file())


def skill_files(folder):
    """The files a skill's version is made of, as {path inside the skill: Path}: SKILL.md, schema.json and every file under examples/.
    A name that starts with a dot is left out: it is what the computer leaves behind (.DS_Store), not part of the skill."""
    found = {}
    for part in VERSION_PARTS:
        path = Path(folder) / part
        for candidate in sorted(path.rglob("*")) if path.is_dir() else [path]:
            name = candidate.relative_to(folder)
            if candidate.is_file() and not any(piece.startswith(".") for piece in name.parts):
                found[name.as_posix()] = candidate
    return found


def version_of(root, name):
    """The version of a skill, one of skill_names(root): a sha256 over the sha256 of each of its files (skill_files) by its path inside
    the skill, in the order of those paths. The same files give the same version in any folder. Raises OSError when a file cannot be read."""
    digests = {path: hashlib.sha256(file.read_bytes()).hexdigest() for path, file in skill_files(skill_folder(root, name)).items()}
    return hashlib.sha256(json.dumps(digests, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def versions_of(root):
    """{skill: version} for every skill of a repo folder, by name. {} when there are none. Raises OSError when a file cannot be read."""
    return {name: version_of(root, name) for name in skill_names(root)}


def read_schema(root, name):
    """A skill's schema.json as a dict, or None when it is missing, cannot be read or is not an object."""
    document = read_json(skill_folder(root, name) / "schema.json")
    return document if isinstance(document, dict) else None


def load_library(root):
    """The Library of a repo folder, or None when the Chief's schema or the drafting skill's is missing (a run cannot be checked then)."""
    chief, drafter = read_schema(root, CHIEF), read_schema(root, DRAFTER)
    if chief is None or drafter is None:
        return None
    found = {}
    folder = Path(root) / FOLDER
    for path in sorted(folder.glob("*/schema.json")):
        name = path.parent.name
        document = read_schema(root, name)
        if name not in (CHIEF, DRAFTER) and document is not None and checks_of(document):
            found[name] = document
    return Library(chief, found, drafter)


def checks_of(skill):
    """The check ids a skill's schema says it handles, as a list ("*" for any). [] when it says none."""
    value = skill.get("x-checks") if isinstance(skill, dict) else None
    return [text for text in value if isinstance(text, str)] if isinstance(value, list) else []


def required_reads_of(skill):
    """The files a skill's schema says a finding of it rests on, relative to inputs/<day>/. [] when it says none."""
    value = skill.get("x-required-reads") if isinstance(skill, dict) else None
    return [text for text in value if isinstance(text, str)] if isinstance(value, list) else []


def first_check(finding):
    """The check id a finding is about, from its `check` ("5", "2, 2b"): the first one written. None when there is none."""
    found = CHECK_ID.search(str(finding.get("check") or "")) if isinstance(finding, dict) else None
    return found.group(0) if found else None


def skill_for_check(library, check_id):
    """The name of the skill whose checks include this check id, or None. A skill that handles any check is not the answer here."""
    return next((name for name, skill in sorted(library.skills.items()) if check_id in checks_of(skill)), None)


def finding_problems(finding, library):
    """What is wrong with the form of one finding, as plain sentences. [] when it fits premarket-run's schema and its own skill's.

    A finding names its skill. The skill must be in the library and must handle the finding's check, and the finding
    must fit the skill's schema once the fields only the Chief writes are set aside."""
    shape = (library.chief.get("properties") or {}).get("findings", {}).get("items")
    problems = jsonschema.validate(finding, shape, ("finding",), library.chief) if shape is not None else []
    if not isinstance(finding, dict):
        return problems
    name = finding.get("skill")
    skill = library.skills.get(name) if isinstance(name, str) else None
    if skill is None:
        if name not in (None, "") and isinstance(name, str):
            problems.append("finding.skill is %r, which is not a skill of the library (%s)." % (name, ", ".join(sorted(library.skills))))
        return problems
    check = first_check(finding)
    handled = checks_of(skill)
    if ANY_CHECK not in handled and check is not None and check not in handled:
        owner = skill_for_check(library, check)
        problems.append("finding.check starts with %s, which %s does not handle (it handles %s)%s." % (
            check, name, ", ".join(handled), "; %s does" % owner if owner else ""))
    own = {key: value for key, value in finding.items() if key not in CHIEF_FIELDS}
    problems += jsonschema.validate(own, skill, ("finding",), skill)
    return list(dict.fromkeys(problems))
