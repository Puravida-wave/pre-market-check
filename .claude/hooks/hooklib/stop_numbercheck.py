"""The number check (`python3 -m premarket cite <day>`) must be the last word: it must come after the last write to the findings or a
draft, as the log says, and its own file, runs/<day>/citation_check.json, must be newer than all of them, as the files say."""
import os

from .stop_session import cited_day, written


def mtime(path):
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return None


def checked_files(folder):
    """The files the number check covers, as paths: findings.json and every draft."""
    drafts = os.path.join(folder, "drafts")
    names = sorted(name for name in os.listdir(drafts) if name.endswith(".md")) if os.path.isdir(drafts) else []
    return [os.path.join(folder, "findings.json")] + [os.path.join(drafts, name) for name in names]


def check_problems(project, day, entries):
    """Why the number check does not cover the last write to the findings or a draft, as sentences. [] when it does.

    Two witnesses must agree. The log: the last `premarket cite <day>` came after the last write. The files: the check's own
    file, citation_check.json, is newer than findings.json and every draft."""
    folder = os.path.join(project, "runs", day)
    command = "python3 -m premarket cite %s" % day
    writes = [(index, os.path.basename(str(entries[index].get("path") or hit[1]).replace("\\", "/")))      # named as the agent spelled it
              for index, hit in ((index, written(entry)) for index, entry in enumerate(entries))
              if hit and hit[0] == day and hit[1] != "readiness_pack.md"]
    cites = [index for index, entry in enumerate(entries) if cited_day(entry) == day]
    if writes and not (cites and cites[-1] > writes[-1][0]):
        return ["The last write (%s) is later than the last number check, or there was none. Run `%s` again, after your last "
                "write." % (writes[-1][1], command)]
    checked = mtime(os.path.join(folder, "citation_check.json"))
    if checked is None:
        return ["There is no number check for %s yet (runs/%s/citation_check.json). Run `%s`." % (day, day, command)]
    newest = max([stamp for stamp in map(mtime, checked_files(folder)) if stamp is not None], default=None)
    if newest is not None and checked <= newest:
        return ["runs/%s/citation_check.json is older than your last write to the findings or a draft. Run `%s` again." % (
            day, command)]
    return []
