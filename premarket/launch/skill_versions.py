"""The record of skill versions: which version of each skill is live, why it changed, what the tests said and who accepted it.

A person proposes a change to a skill as a file (feedback/proposals/<date>-<skill>.md), makes the change by hand, and then accepts it:

    python3 -m premarket skill accept borrow-followup --because feedback/proposals/2026-12-10-borrow-followup.md --by "Ana Silva"
    python3 -m premarket skill versions [borrow-followup]

`accept` checks that the skill is there, that the person is saved in config/people.json (premarket/core/people.py) and that the proposal is
a file. The proposal is checked by its path only: what is in it is never read. It works out the skill's version, runs the eval gate
(scripts/ci_evals_gate.py: the engine against the answer keys, no model), and only when the gate passes adds one line to
runs/skill_versions.jsonl:

    {"skill", "version", "previous", "because_of", "tests": {"passed", "summary"}, "accepted_by", "role", "at"}

`previous` is the last version accepted of that skill, or null. Another program imports the file into the history database, so the keys
and their order stay as they are. When the gate fails nothing is written and the gate's own words are shown. When the version is the one
accepted last, the gate is not run: "Nothing changed in <skill> since version <v>." `versions` lists what is on record, newest first,
and says whether the files now are one of the accepted versions.

A skill's version is a sha256 over its SKILL.md, its schema.json and its examples/ (premarket/skills/skills.py, `version_of`). The record of an
agent run holds the version of every skill, worked out by the same function (premarket/agent/record.py), so a run links to the exact
versions it used.

Nobody is refused for a role. config/desk.json gives no role a permission for this, and none is made up here: any person saved at the
desk may accept, and their role is written beside their name. The command is a person's. The guard hook does not let the agent run it,
and does not let it write the record.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from premarket.launch import commands
from premarket.core import people
from premarket.skills import skills
from premarket.core.atomic import parse_json
from premarket.core.recording import Recording
from premarket.core.settings import SettingError, person as checked_name
from premarket.core.textutil import clip, complain, say
from premarket.core.timeutil import iso_z

LOG = "runs/skill_versions.jsonl"
SHORT = 12                  # how much of a version a sentence shows
SUMMARY_LIMIT = 600         # how much of the gate's words the record keeps


class SkillVersionError(ValueError):
    """A skill cannot be accepted or listed. The message says why, in plain words, and that nothing was changed."""


def short(version: str) -> str:
    """A version as a sentence shows it."""
    return version[:SHORT]


# ---- the record ------------------------------------------------------------------------------------------------
def read_accepted(root: Any) -> List[Dict[str, Any]]:
    """Every accepted version on record, oldest first. [] when nothing has been accepted. Raises SkillVersionError when the record cannot
    be read, or holds a line that is not an accepted version: it is never taken for an empty record, or the next line would have the
    wrong `previous`."""
    try:
        text = (Path(root) / LOG).read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except (OSError, UnicodeDecodeError) as problem:
        raise SkillVersionError("%s could not be read (%s). Nothing was changed." % (LOG, getattr(problem, "strerror", None) or "not text"))
    found = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            entry = parse_json(line)
        except ValueError:
            entry = None
        if not (isinstance(entry, dict) and isinstance(entry.get("skill"), str) and isinstance(entry.get("version"), str)):
            raise SkillVersionError("%s has a line that is not an accepted version (line %d). It was left as it is. Nothing was changed."
                                    % (LOG, number))
        found.append(entry)
    return found


def last_accepted(root: Any, skill: str) -> Optional[Dict[str, Any]]:
    """The line of the last version accepted of this skill, or None when none was."""
    return next((entry for entry in reversed(read_accepted(root)) if entry["skill"] == skill), None)


def append_record(root: Any, record: Dict[str, Any]) -> None:
    """Add one line to the record, the way the log of the agent's runs gets one. Raises OSError, adding nothing."""
    path = Path(root) / LOG
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), "a", encoding="utf-8") as stream:
        stream.write(json.dumps(record) + "\n")


def summary_of(said: str) -> str:
    """What the gate said, for the record: its result lines (they begin ok or FAIL) on one line, cut at SUMMARY_LIMIT."""
    lines = [" ".join(line.split()) for line in said.splitlines() if line.startswith(("ok ", "FAIL "))]
    return clip("; ".join(lines), SUMMARY_LIMIT) if lines else "The eval gate passed."


# ---- accepting a version -----------------------------------------------------------------------------------------
def need_skill(root: Any, skill: str) -> None:
    """Raises SkillVersionError unless `skill` is the name of a skill of the repo, spelled as its folder is."""
    names = skills.skill_names(root)
    if skill not in names:
        raise SkillVersionError("There is no skill called %r in %s. The skills are: %s. Nothing was changed." % (
            clip(skill, 40), skills.FOLDER, ", ".join(names) or "none"))


def saved_person(root: Any, skill: str, by: str) -> Dict[str, Any]:
    """The entry in config/people.json of the person who accepts: they must have said who they are (Step 0 of the app). Their role is
    theirs as saved: nobody is refused for it. Raises SkillVersionError."""
    try:
        name = checked_name(by, "who accepts it, with your own name")
        saved = people.person_named(Path(root) / "config", name)
    except (SettingError, people.DeskError) as problem:
        raise SkillVersionError(str(problem))
    if saved is None:
        raise SkillVersionError("%s has not said who they are, so %s was not accepted. Step 0 of the app saves a name and a role. "
                                "Nothing was changed." % (name, skill))
    return saved


def proposal_path(root: Any, because: str) -> str:
    """The proposal as the record names it: its path from the repo's folder when it is inside it, else the path it has. Raises
    SkillVersionError when it is not a file. Only the path is looked at: what the file says is never read."""
    path = Path(root) / because
    if not path.is_file():
        raise SkillVersionError("The proposal %r is not a file. Give its path, like feedback/proposals/<date>-<skill>.md. Nothing was "
                                "changed." % clip(because, 200))
    try:
        return path.resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return os.path.abspath(str(path))


def current_version(root: Any, skill: str) -> str:
    """skills.version_of, with a file that cannot be read said in plain words. Raises SkillVersionError."""
    try:
        return skills.version_of(root, skill)
    except OSError as problem:
        raise SkillVersionError("The files of %s could not be read (%s). Nothing was changed." % (skill, problem.strerror or "no reason given"))


def previous_version(root: Any, skill: str, version: str) -> Optional[str]:
    """The last version accepted of this skill, or None when none was. Raises SkillVersionError when that is `version`: nothing changed."""
    last = last_accepted(root, skill)
    if last is not None and last["version"] == version:
        raise SkillVersionError("Nothing changed in %s since version %s." % (skill, short(version)))
    return last["version"] if last is not None else None


def accept(root: Any, skill: str, because: str, by: str, gate: Callable[[Any], Tuple[bool, str]] = commands.run_gate,
           now: Optional[datetime] = None) -> Dict[str, Any]:
    """Accept a skill as its files are now: check the skill, the person and the proposal, work out the version, run `gate` (the repo's
    folder in, (passed, what it said) out) and, only when it passed, add one line to the record. Returns that line. Raises
    SkillVersionError, adding nothing.

    When the gate is done the version is worked out again, and the last accepted version is read again, under the record's lock
    (premarket/core/recording.py): files that changed while it ran were not the files it ran for, and another accept may have come in."""
    root = Path(root)
    need_skill(root, skill)
    who = saved_person(root, skill, by)
    proposal = proposal_path(root, because)
    version = current_version(root, skill)
    previous_version(root, skill, version)              # refuses now, before the gate is run, when nothing changed
    passed, said = gate(root)
    if not passed:
        raise SkillVersionError("The eval gate did not pass, so %s was not accepted. Nothing was changed." % skill)

    def check() -> Tuple[Dict[str, Any], Callable[[], None]]:
        if current_version(root, skill) != version:
            raise SkillVersionError("%s changed while the eval gate ran, so its answer is not about these files. Run it again. Nothing "
                                    "was changed." % skill)
        record = {"skill": skill, "version": version, "previous": previous_version(root, skill, version), "because_of": proposal,
                  "tests": {"passed": True, "summary": summary_of(said)}, "accepted_by": who["name"],
                  "role": str(who.get("role") or ""), "at": iso_z(now or datetime.now(timezone.utc))}
        return record, lambda: append_record(root, record)

    try:
        with Recording(root / "runs", root / LOG, check) as change:
            change.write()
    except OSError as problem:
        raise SkillVersionError("%s could not be written (%s). Nothing was changed." % (LOG, problem.strerror or "no reason given"))
    return change.record


# ---- the commands ------------------------------------------------------------------------------------------------
def role_labels(root: Any) -> Dict[str, str]:
    """{role: label} from config/desk.json. {} when the desk's file cannot be used: a role is then shown as it was saved."""
    try:
        roles, _ = people.read_rules(Path(root) / "config")
    except people.DeskError:
        return {}
    return {role: details["label"] for role, details in roles.items()}


def who_words(name: str, role: str, labels: Dict[str, str]) -> str:
    """'Ana Silva, AOMC analyst': the name and the role as the desk words it, or as it was saved when the desk does not know it."""
    return ", ".join(part for part in (name, labels.get(role, role)) if part)


def listing(root: Any, names: List[str], accepted: List[Dict[str, Any]], labels: Dict[str, str]) -> List[str]:
    """The lines `versions` shows: each skill, then its accepted versions newest first. The row of the version the files have now is
    marked `now`; when the files are not one of them, a row of their own says they are not accepted yet."""
    lines = []
    for skill in names:
        now = current_version(root, skill)
        rows = [entry for entry in reversed(accepted) if entry["skill"] == skill]
        marked = next((index for index, entry in enumerate(rows) if entry["version"] == now), None)
        lines.append(skill)
        if marked is None:
            lines.append("  %-3s  %s  not accepted yet" % ("now", short(now)))
        for index, entry in enumerate(rows):
            lines.append("  %-3s  %s  accepted %s by %s, because of %s" % (
                "now" if index == marked else "", short(entry["version"]), entry.get("at") or "",
                who_words(str(entry.get("accepted_by") or ""), str(entry.get("role") or ""), labels), entry.get("because_of") or ""))
    return lines


def command_accept(root: Path, args: Any) -> int:
    record = accept(root, args.skill, args.because, args.by)
    follows = "after version %s" % short(record["previous"]) if record["previous"] else "its first"
    say("Accepted %s as version %s, %s." % (record["skill"], short(record["version"]), follows))
    say("Accepted by %s, at %s, because of %s. Written to %s." % (
        who_words(record["accepted_by"], record["role"], role_labels(root)), record["at"], record["because_of"], LOG))
    return 0


def command_versions(root: Path, args: Any) -> int:
    if args.skill is not None:
        need_skill(root, args.skill)
    names = [args.skill] if args.skill is not None else skills.skill_names(root)
    if not names:
        say("There are no skills in %s." % skills.FOLDER)
        return 0
    say("\n".join(listing(root, names, read_accepted(root), role_labels(root))))
    return 0


def command_skill(args: Any) -> int:
    """skill accept | skill versions. 0 when it is done, 2 when it could not be, with the reason on the error stream."""
    root = Path(args.root).resolve()
    try:
        return command_accept(root, args) if args.skill_action == "accept" else command_versions(root, args)
    except SkillVersionError as problem:
        complain(str(problem))
        return 2
    except OSError as problem:      # the folder of the skills itself: every file a skill is made of is read through current_version
        complain("%s could not be read (%s). Nothing was changed." % (skills.FOLDER, problem.strerror or "no reason given"))
        return 2
