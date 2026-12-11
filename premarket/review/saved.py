"""The saved run: a finished morning to load when a person's own agent run fails or runs into a rate limit.

It lives in docs/example-runs/<day>/: the findings, the readiness pack, one draft per owner, and the log of the calls the run
made (saved_activity.jsonl). Loading it puts the findings, the pack and the drafts in runs/<day>/ and adds the saved calls to the
guard's log, so the cite check and the path check run over it as they would over a run of the person's own. It also says on the
board why the notes are there: runs/<day>/agent_status.json, state ran, with the reason that they are the saved run's.

It never copies, changes or removes a decision (approvals.json, confirmations.json), and it refuses while any is on record:
loading would change the text the decisions were made on. docs/example-runs/practice/README.md says what the saved run is and
the one deliberate miss it carries.
"""
from __future__ import annotations

from pathlib import Path

from premarket.agent import stage as agent_stage
from premarket.pipeline import staleness
from premarket.core.atomic import parse_json, write_bytes

SAVED_FOLDER = ("docs", "example-runs")
AGENT_FILES = ("findings.json", "readiness_pack.md")
DECISION_FILES = ("approvals.json", "confirmations.json")
SAVED_LOG = "saved_activity.jsonl"
LOG = ("runs", ".activity.jsonl")


class SavedRunError(Exception):
    """The saved run cannot be loaded. The message says why, in plain words."""


def folder_of(root, day):
    return Path(root).joinpath(*SAVED_FOLDER) / day


def has_saved_run(root, day):
    """True when docs/example-runs/<day>/ holds a finished run to load."""
    return (folder_of(root, day) / "findings.json").is_file()


def saved_files(root, day):
    """{path under runs/<day>/: the saved file}: the findings, the pack and every draft. Nothing else is ever copied."""
    base = folder_of(root, day)
    found = {name: base / name for name in AGENT_FILES if (base / name).is_file() and not (base / name).is_symlink()}
    drafts = base / "drafts"
    if drafts.is_dir():
        for path in sorted(drafts.glob("*.md")):
            if path.is_file() and not path.is_symlink():
                found["drafts/" + path.name] = path
    return found


def holds_a_decision(path):
    """True when this file has a person's decision in it, or may have. A file that cannot be read is not guessed at."""
    path = Path(path)
    if not path.is_file():
        return False
    try:
        records = parse_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    return bool(records) if isinstance(records, list) else True


def saved_session(root, day):
    """The session id of the saved calls, or None when the saved run has no log."""
    log = folder_of(root, day) / SAVED_LOG
    if not log.is_file():
        return None
    for line in log.read_text(encoding="utf-8").splitlines():
        try:
            record = parse_json(line)
        except ValueError:
            continue
        if isinstance(record, dict) and isinstance(record.get("session"), str):
            return record["session"]
    return None


def refusal(root, day):
    """The sentence that says why the saved run cannot be loaded now, or None when it can."""
    if not has_saved_run(root, day):
        days = sorted(path.name for path in Path(root).joinpath(*SAVED_FOLDER).glob("*") if (path / "findings.json").is_file())
        return "There is no saved run for %s.%s Nothing was loaded." % (day, " Days that have one: %s." % ", ".join(days) if days else "")
    folder = Path(root) / "runs" / day
    held = [name for name in DECISION_FILES if holds_a_decision(folder / name)]
    if held:
        return ("A person has already decided something on %s (%s), and loading the saved run would change the text those "
                "decisions were made on. A decision is never overwritten. Nothing was loaded." % (day, " and ".join(held)))
    return None


def load_saved_run(root, day):
    """Put the saved findings, pack and drafts in runs/<day>/ and add the saved calls to the log. Returns what it loaded.

    Raises SavedRunError, changing nothing, when the saved run cannot be loaded (see `refusal`). Loading twice leaves the same
    files, and the saved calls are added to the log once."""
    problem = refusal(root, day)
    if problem:
        raise SavedRunError(problem)
    folder = Path(root) / "runs" / day
    loaded = []
    for relative, source in saved_files(root, day).items():
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        write_bytes(target, source.read_bytes())
        loaded.append(relative)
    staleness.keep_example_settings(folder_of(root, day), folder)      # the settings it was written under, so a later change is named
    agent_stage.write_status(root, day, agent_stage.RAN, "These notes are from the saved run: the agents did not run on this machine.",
                             saved=True)
    stale = sorted(path.name for path in (folder / "drafts").glob("*.md") if "drafts/" + path.name not in loaded) \
        if (folder / "drafts").is_dir() else []
    for name in stale:   # a draft of the failed run that the saved run does not have: left out of the loaded morning
        (folder / "drafts" / name).unlink()
    return {"loaded": loaded, "removed_drafts": stale, "calls_added": add_saved_calls(root, day)}


def add_saved_calls(root, day):
    """Append the saved run's calls to runs/.activity.jsonl, once. Returns how many it added."""
    session = saved_session(root, day)
    if session is None:
        return 0
    log = Path(root).joinpath(*LOG)
    log.parent.mkdir(parents=True, exist_ok=True)
    if log.is_file() and ('"session": "%s"' % session).encode("utf-8") in log.read_bytes():
        return 0
    data = (folder_of(root, day) / SAVED_LOG).read_bytes()
    if not data.endswith(b"\n"):
        data += b"\n"
    with open(str(log), "ab") as handle:
        handle.write(data)
    return data.count(b"\n")
