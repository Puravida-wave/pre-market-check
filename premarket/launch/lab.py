"""The workshop's start state, and the way back to it.

workshop/workshop.json says where the files are. workshop/start/ holds the files `lab workshop` puts in place (they mirror the
repo: workshop/start/config/thresholds.json is the start version of config/thresholds.json). workshop/finished/chapter-N/ holds
the finished files of chapter N, and workshop/unbuilt/chapter-N/ the version of them to build from.

    python3 -m premarket lab workshop           put the repo in the workshop's start state (facilitator only)
    python3 -m premarket lab workshop --yes     the same, and clear what the last group left: the reset between groups
    python3 -m premarket lab solve <chapter>    copy the finished files of chapter 3 or 4 into place (facilitator only)
    python3 -m premarket lab unbuild <chapter>  take the finished files of chapter 3 out again, to build them by hand
    python3 -m premarket lab example [day]      load the finished example run of a day, when the agent's own run is not done in
                                                time (facilitator only)

`lab workshop` is the state the room starts from: everything is built, the approval-ratio rule of chapter 3 and its test included,
so every person's checks give the same answers. The room writes the answer key and the next actions of the job card. The Chief's
files (the short rules file CLAUDE.md, the skill, the hook and the settings) are put in place finished, so the full run uses them.
The job card is empty, in role words, and all four helpers are finished and read-only, so the full run can start at the end of the
first chapter. Run it again and it changes nothing.

`lab workshop --yes` is the reset between two groups: it also replaces the files a group changed, and removes what the group left
behind (everything in runs/, the answer key and the schedule) and puts the practice morning's borrow data back as the client sent
it.

`lab solve 3` puts the finished approval-ratio rule and its test in place. `lab solve 4` puts the finished brief of the
prices-positions helper in place. A file somebody has changed is not replaced without --yes.

`lab unbuild 3` is for whoever builds the rule by hand: it puts the borrow check without the rule in place and removes the rule's
test. A file somebody has changed is not replaced or removed without --yes. `lab solve 3` and `lab workshop` put the finished rule
back.

`lab example` copies only what an agent run writes (findings.json, readiness_pack.md and drafts/) from
docs/example-runs/<day>/ into runs/<day>/. It never copies, changes or removes a decision (approvals.json and
confirmations.json), and it refuses to run when a person has decided anything on the day. It leaves what the
engine wrote alone, then runs the cite check and says in plain words what still needs doing.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from premarket.review import gate
from premarket.core import people
from premarket.pipeline import staleness
from premarket.core.atomic import parse_json, read_json, write_bytes
from premarket.days.reading import counts, look, waiting_text
from premarket.core.textutil import plural
from premarket.core.timeutil import parse_utc

PRACTICE = "practice"                    # the workshop's morning: the app's answer key and the finished example are for it
WORKSHOP = "workshop"                    # the folder that holds workshop.json, start/ and finished/
PRACTICE_DATA = ("borrow_check.csv",)    # the files of the practice morning a person may change. Everything else is as it arrived
PRACTICE_ORIGINAL = "sample_day"         # the client's files exactly as received: the practice morning is a copy of them

# What a child process runs to get the evidence sheet. It never goes through the CLI, so it writes nothing.
# Anything the engine's own code prints goes to stderr, so stdout holds the JSON and nothing else.
ENGINE_SNIPPET = ("import contextlib, json, sys\n"
                  "with contextlib.redirect_stdout(sys.stderr):\n"
                  "    from premarket.pipeline.runner import build_evidence\n"
                  "    evidence = build_evidence(sys.argv[1], sys.argv[2], sys.argv[3])\n"
                  "print(json.dumps(evidence))\n")


def front_matter(text):
    """(meta, body) of a Markdown file that starts with a --- block. tools may be a comma list or a YAML list."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return {}, text
    meta, key = {}, None
    for line in lines[1:end]:
        item = re.match(r"^\s*-\s+(.*)$", line)
        pair = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if item and key is not None:
            meta[key] = (meta[key] if isinstance(meta[key], list) else []) + [item.group(1).strip()]
        elif pair:
            key = pair.group(1)
            meta[key] = pair.group(2).strip()
        elif key is not None and line.strip() and isinstance(meta[key], str):
            meta[key] = (meta[key] + " " + line.strip()).strip()  # a folded description
    return meta, "\n".join(lines[end + 1:])


# ---- the repo folder, as the hook check and the ready check ask about it ---------------------------
class Lab:
    def __init__(self, root):
        self.root = Path(root)

    def path(self, *parts):
        return self.root.joinpath(*parts)

    def evidence(self):
        """(evidence, None) from a fresh run of the practice morning, or (None, a sentence saying why not).

        The engine runs in a child process from this folder, so it is the code and the config in the folder that run."""
        if not self.path("inputs", PRACTICE).is_dir():
            return None, "inputs/%s is missing, so there is nothing to run." % PRACTICE
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        env.pop("PYTHONPATH", None)
        env.pop("PYTHONSAFEPATH", None)   # the child must import the engine from this folder, not an installed one
        done = subprocess.run([sys.executable, "-c", ENGINE_SNIPPET, PRACTICE, str(self.path("inputs")),
                               str(self.path("config", "thresholds.json"))],
                              cwd=str(self.root), env=env, capture_output=True, text=True, timeout=120)
        if done.returncode != 0:
            last = (done.stderr.strip().splitlines() or ["no message"])[-1]
            return None, "The engine could not run %s: %s" % (PRACTICE, last)
        return parse_json(done.stdout), None


def run_hook(lab, call, executable=None):
    """The exit code of .claude/hooks/guard.py for one tool call, or None when the hook is not there.

    executable: the Python to start it with. The default is the one running now; the ready check passes the
    `python3` command, because that is what Claude Code starts the hook with."""
    hook = lab.path(".claude", "hooks", "guard.py")
    if not hook.is_file():
        return None
    # PREMARKET_ACTIVITY=off: a check of the hook is not the agent at work, so it leaves nothing in runs/.
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(lab.root), PYTHONDONTWRITEBYTECODE="1", PREMARKET_ACTIVITY="off")
    done = subprocess.run([executable or sys.executable, str(hook)], input=json.dumps(call), cwd=str(lab.root), env=env,
                          capture_output=True, text=True, timeout=60)
    return done.returncode


def python_version_of(executable):
    """(major, minor, micro) of the Python this command starts, or None when it does not start one.

    A name on the PATH is not proof that it runs: on Windows `python3` can be a shortcut that only offers to
    install Python. So the ready check starts it and asks."""
    try:
        done = subprocess.run([executable, "-c", "import sys; print('%d.%d.%d' % sys.version_info[:3])"],
                              capture_output=True, text=True, timeout=30)
        numbers = done.stdout.strip().split(".")
        if done.returncode != 0 or len(numbers) != 3:
            return None
        return tuple(int(number) for number in numbers)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def hook_wired(settings, tool):
    """True when a PreToolUse entry in the settings runs guard.py before this tool."""
    for entry in ((settings.get("hooks") or {}).get("PreToolUse") or []):
        if not isinstance(entry, dict):
            continue
        matcher = str(entry.get("matcher") or "")
        covers = matcher in ("", "*") or tool in matcher.split("|")
        if covers and any("guard.py" in str(hook.get("command") or "") for hook in entry.get("hooks") or []
                          if isinstance(hook, dict)):
            return True
    return False


# ---- the files of the workshop -------------------------------------------------------------------------
def load_workshop(root):
    """workshop/workshop.json as a dict: {"start": folder, "chapters": [{"n", "name", "folder", "in_the_start_state"}]}. A chapter
    that can be built by hand also has "unbuilt", the folder of the version to build from, and "what", what it builds."""
    return parse_json((Path(root) / WORKSHOP / "workshop.json").read_text(encoding="utf-8"))


def folder_files(root, folder):
    """{repo-relative path: file} for the files under workshop/<folder>/."""
    base = Path(root) / WORKSHOP / folder
    found = {}
    if base.is_dir():
        for path in sorted(base.rglob("*")):
            if path.is_file() and path.name != ".DS_Store":
                found[path.relative_to(base).as_posix()] = path
    return found


def find_chapter(chapters, target):
    try:
        number = int(target)
    except (TypeError, ValueError):
        return None
    return next((chapter for chapter in chapters if chapter["n"] == number), None)


def known_versions(root, workshop):
    """{repo-relative path: [bytes of every version of it the workshop ships: the start one, each chapter's finished one and each
    chapter's unbuilt one]}"""
    known = {}
    chapters = workshop["chapters"]
    folders = [workshop["start"]] + [chapter["folder"] for chapter in chapters] + [c["unbuilt"] for c in chapters if c.get("unbuilt")]
    for folder in folders:
        for rel, path in folder_files(root, folder).items():
            known.setdefault(rel, []).append(path.read_bytes())
    return known


def put_in_place(root, plan, workshop, yes, action, take_out=()):
    """Copy the planned files ({repo-relative path: (label, file)}) into the repo, remove the files in `take_out` ({repo-relative
    path: label}), and say what happened to each.

    A file that differs from every version the workshop ships is somebody's own work: it is not replaced or removed without --yes.
    Returns the exit code."""
    take_out = dict(take_out)
    known = known_versions(root, workshop)
    own_work = []
    for rel, (label, source) in plan.items():
        target_path = Path(root) / rel
        if target_path.is_file():
            current = target_path.read_bytes()
            if current != source.read_bytes() and current not in known.get(rel, []):
                own_work.append(rel)
    own_work += [rel for rel in take_out if (Path(root) / rel).is_file() and (Path(root) / rel).read_bytes() not in known.get(rel, [])]
    if own_work and not yes:
        verb, nothing = ("overwrite or remove", "Nothing was changed") if take_out else ("overwrite", "Nothing was copied")
        print("These files differ from every version the workshop ships, so %s would %s your own work:" % (action, verb))
        for rel in own_work:
            print("  %s" % rel)
        print("%s. Run again with --yes to %s them." % (nothing, verb))
        return 1
    for rel, (label, source) in plan.items():
        target_path = Path(root) / rel
        shown = rel + (" (%s)" % label if label else "")
        if target_path.is_file() and target_path.read_bytes() == source.read_bytes():
            print("already in place  %s" % shown)
            continue
        target_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(str(source), str(target_path))
        print("copied  %s" % shown)
    for rel, label in take_out.items():
        target_path = Path(root) / rel
        shown = rel + (" (%s)" % label if label else "")
        if not target_path.is_file():
            print("already gone  %s" % shown)
            continue
        target_path.unlink()
        print("removed  %s" % shown)
    return 0


def workshop_plan(root, workshop):
    """{repo-relative path: (label, file)} for every file `lab workshop` puts in place: everything in workshop/start/, and the
    finished files of the chapters the start state has already (`in_the_start_state`)."""
    plan = {rel: ("", path) for rel, path in folder_files(root, workshop["start"]).items()}
    for chapter in workshop["chapters"]:
        if chapter.get("in_the_start_state"):
            for rel, path in folder_files(root, chapter["folder"]).items():
                plan[rel] = ("chapter %d" % chapter["n"], path)
    return plan


def workshop_gaps(root):
    """The repo-relative files `lab workshop` would still change here: missing, or not the workshop's version. [] when the
    workshop's start state is in place. It only compares files: nothing is run."""
    root = Path(root)
    plan = workshop_plan(root, load_workshop(root))
    return sorted(rel for rel, (_, source) in plan.items()
                  if not (root / rel).is_file() or (root / rel).read_bytes() != source.read_bytes())


CARD = "agent.json"


def changes_since_the_start(root):
    """workshop_gaps, less what Step 0 itself writes: the job card is left out when it differs from the workshop's only by the
    name and role of a person who saved who they are (people.as_step_0_leaves_it). A person who has done Step 0 and nothing else
    has changed nothing since the start. `lab workshop` and the reset still put the card back: they go by workshop_gaps."""
    root = Path(root)
    gaps = workshop_gaps(root)
    if CARD in gaps:
        shipped = workshop_plan(root, load_workshop(root))[CARD][1]
        if people.as_step_0_leaves_it(root, read_json(root / CARD), read_json(shipped)):
            gaps.remove(CARD)
    return gaps


def unbuild_plan(root, chapter):
    """({path: file} of a chapter's unbuilt files, [the paths only its finished version has]): what `lab unbuild` copies and removes."""
    unbuilt = folder_files(root, chapter["unbuilt"])
    return unbuilt, [rel for rel in folder_files(root, chapter["folder"]) if rel not in unbuilt]


def unbuilt_chapters(root):
    """The chapters whose unbuilt version is in place here: every unbuilt file as the workshop ships it, and none of the files only
    the finished version has. It only compares files: nothing is run."""
    root = Path(root)
    found = []
    for chapter in load_workshop(root)["chapters"]:
        if not chapter.get("unbuilt"):
            continue
        unbuilt, only_finished = unbuild_plan(root, chapter)
        in_place = all((root / rel).is_file() and (root / rel).read_bytes() == path.read_bytes() for rel, path in unbuilt.items())
        if unbuilt and in_place and not any((root / rel).exists() for rel in only_finished):
            found.append(chapter)
    return found


def command_workshop(root, yes):
    """The workshop's start state: everything the system needs is in place, finished.

    With --yes it is also the reset between two groups: files a group changed are replaced, and what it left is removed."""
    workshop = load_workshop(root)
    code = put_in_place(root, workshop_plan(root, workshop), workshop, yes, "setting up the workshop")
    if code == 0:
        if yes:
            clear_what_a_group_left(root)
        print("The workshop start state is in place. The room writes the answer key and the next actions.")
    return code


def command_solve(root, target, yes):
    """The finished files of one chapter, put in place for someone who has to catch up."""
    workshop = load_workshop(root)
    chapter = find_chapter(workshop["chapters"], target)
    if chapter is None:
        print("There are no finished files for chapter %s. The chapters that have some: %s." % (
            target, ", ".join(str(c["n"]) for c in workshop["chapters"])), file=sys.stderr)
        return 2
    plan = {rel: ("chapter %d" % chapter["n"], path) for rel, path in folder_files(root, chapter["folder"]).items()}
    return put_in_place(root, plan, workshop, yes, "solving chapter %d" % chapter["n"])


def command_unbuild(root, target, yes):
    """The unbuilt version of one chapter, put in place for whoever builds it by hand: its unbuilt files are copied, and the files
    only its finished version has are removed."""
    workshop = load_workshop(root)
    chapter = find_chapter(workshop["chapters"], target)
    if chapter is None or not chapter.get("unbuilt"):
        print("There is no unbuilt version of chapter %s, so there is nothing to take out. The chapters that have one: %s." % (
            target, ", ".join(str(c["n"]) for c in workshop["chapters"] if c.get("unbuilt"))), file=sys.stderr)
        return 2
    number = chapter["n"]
    unbuilt, only_finished = unbuild_plan(root, chapter)
    plan = {rel: ("chapter %d, to build" % number, path) for rel, path in unbuilt.items()}
    code = put_in_place(root, plan, workshop, yes, "taking chapter %d out" % number,
                        take_out={rel: "chapter %d" % number for rel in only_finished})
    if code == 0:
        print("Chapter %d is taken out: %s is yours to build by hand. `python3 -m premarket lab solve %d` puts the finished one back."
              % (number, chapter["what"], number))
    return code


# What a session leaves behind that is not a start file. `lab workshop --yes` removes these, and everything in runs/, so the
# next group starts clean and `usage` starts at "never used". Reference runs live in docs/example-runs/.
LEFTOVERS = ("evals/golden/%s.agent.json" % PRACTICE, "config/schedule.json", "config/people.json")


def remove(path, root):
    path = Path(path)
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(str(path))
    else:
        return
    print("removed %s" % path.relative_to(root).as_posix())


def restore_practice(root):
    """Put the practice morning's borrow data back as the client sent it. Returns the files it changed.

    Raises FileNotFoundError when the original is not there. A person may change nothing else of the day."""
    changed = []
    for rel in PRACTICE_DATA:
        original = Path(root) / "inputs" / PRACTICE_ORIGINAL / rel
        target = Path(root) / "inputs" / PRACTICE / rel
        if not target.parent.is_dir():
            continue      # a copy of the repo without the practice morning has nothing to put back
        data = original.read_bytes()
        if not target.is_file() or target.read_bytes() != data:
            write_bytes(target, data)
            changed.append(rel)
    return changed


# The three examples of how the agent learns (docs/agents.md): one approved open issue in memory/, one rejected draft with its reason
# in feedback/, and one proposed change in feedback/proposals/. They are marked as examples. Their pristine copies are in
# examples/loop/, in the same places, and a reset puts exactly those back and removes whatever a group added beside them.
LOOP_COPIES = ("examples", "loop")
LOOP_FOLDERS = ("memory", "feedback")


def loop_examples(root):
    """{repo-relative path: file in examples/loop/} for each shipped example of memory/ and feedback/."""
    base = Path(root).joinpath(*LOOP_COPIES)
    return {path.relative_to(base).as_posix(): path for path in sorted(base.rglob("*")) if path.is_file()} if base.is_dir() else {}


def reset_the_loop(root):
    """memory/ and feedback/ hold the shipped examples and nothing else: what a group added is removed, what it changed is put back."""
    root = Path(root)
    wanted = loop_examples(root)
    for folder in LOOP_FOLDERS:
        base = root / folder
        for path in sorted(base.rglob("*"), reverse=True) if base.is_dir() else []:
            if path.is_file() and path.relative_to(root).as_posix() not in wanted:
                remove(path, root)
            elif path.is_dir() and not any(path.iterdir()):
                path.rmdir()
    for rel, source in wanted.items():
        target = root / rel
        if not target.is_file() or target.read_bytes() != source.read_bytes():
            target.parent.mkdir(parents=True, exist_ok=True)
            write_bytes(target, source.read_bytes())
            print("copied  %s (the example, as shipped)" % rel)


def clear_what_a_group_left(root):
    """Everything in runs/, the files in LEFTOVERS, the memory and feedback a group added, and the practice borrow data as it
    arrived: the next group starts clean."""
    root = Path(root)
    runs = root / "runs"
    for target in [root / rel for rel in LEFTOVERS] + (sorted(runs.iterdir()) if runs.is_dir() else []):
        remove(target, root)
    reset_the_loop(root)
    try:
        for rel in restore_practice(root):
            print("copied  inputs/%s/%s (as the client sent it)" % (PRACTICE, rel))
    except FileNotFoundError as problem:
        print("Could not put the practice morning's borrow data back: %s is missing." % problem.filename, file=sys.stderr)


# ---- the finished example run --------------------------------------------------------------------------------
# For the facilitator, when a person's own agent run is not done in time. It copies what an agent run writes, and
# nothing a person or the engine wrote.
EXAMPLE_FOLDER = ("docs", "example-runs")
AGENT_FILES = ("findings.json", "readiness_pack.md")             # and every draft in drafts/: all an agent run writes
DECISION_FILES = ("approvals.json", "confirmations.json")        # a person's word: never copied, never replaced
ACTIVITY_LOG = ("runs", ".activity.jsonl")                       # the guard hook adds a line for every call the agent makes
AGENT_QUIET_SECONDS = 90                                          # no call for this long: the agent is taken to be stopped
LOG_TAIL_BYTES = 256 * 1024                                       # the log can be 20 MB: only its end is read
CITE_SECONDS = 120
DAY_NAME = re.compile(r"[A-Za-z0-9_]{1,64}")


def days_with_an_example(root):
    base = Path(root).joinpath(*EXAMPLE_FOLDER)
    if not base.is_dir():
        return []
    return sorted(path.name for path in base.iterdir() if path.is_dir() and (path / "findings.json").is_file())


def example_outputs(root, day):
    """{path under runs/<day>/: the example file}: findings.json, readiness_pack.md and drafts/*.md, and nothing else.

    The engine's own files are made again by the engine, and the example's approvals.json and confirmations.json
    are somebody else's decisions, so none of them is on this list."""
    base = Path(root).joinpath(*EXAMPLE_FOLDER) / day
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
        text = path.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return True
    if not text.strip():
        return False
    try:
        records = parse_json(text)
    except ValueError:
        return True
    return bool(records) if isinstance(records, list) else True


def seconds_since_the_agent_acted(root, now=None):
    """Seconds since the guard hook last logged a call, or None when the log says nothing.

    The hook logs every call an agent makes, whether the app started it or a person did in a terminal. That log is the
    one sign of a running agent the files hold. Nothing is written when the hook is off (PREMARKET_ACTIVITY=off)."""
    path = Path(root).joinpath(*ACTIVITY_LOG)
    if path.is_symlink() or not path.is_file():
        return None
    try:
        with open(str(path), "rb") as handle:
            handle.seek(0, os.SEEK_END)
            handle.seek(max(0, handle.tell() - LOG_TAIL_BYTES))
            tail = handle.read()
    except OSError:
        return None
    newest = None
    for raw in tail.split(b"\n"):
        try:
            record = parse_json(raw.decode("utf-8", "replace"))
            moment = parse_utc(record["ts"]) if "tool" in record else None
        except (ValueError, KeyError, TypeError, AttributeError):
            continue   # the first line of the tail may be cut
        if moment is None:
            continue   # a line that is not a call, such as the one a reset leaves
        if newest is None or moment > newest:
            newest = moment
    if newest is None:
        return None
    age = ((now or datetime.now(timezone.utc)) - newest).total_seconds()
    return age if age > -300 else None   # a time far in the future is a wrong clock, not a sign of anything


def run_cite_check(root, day):
    """(exit code, what it printed) of `python3 -m premarket cite <day>` run by the repo's own code, or (None, why)."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONSAFEPATH", None)   # the child must import the engine from this folder, not an installed one
    try:
        done = subprocess.run([sys.executable, "-m", "premarket", "cite", day], cwd=str(root), env=env,
                              capture_output=True, text=True, timeout=CITE_SECONDS)
    except (OSError, subprocess.SubprocessError) as problem:
        return None, "The cite check could not run: %s." % (getattr(problem, "strerror", None) or type(problem).__name__)
    return done.returncode, (done.stdout + done.stderr).rstrip()


def out_of_date_only(root, day):
    """The setting that moved, in the cite check's words, when the check on record found the findings out of date and nothing wrong;
    None for any other result."""
    check = read_json(Path(root) / "runs" / day / "citation_check.json")
    if isinstance(check, dict) and gate.is_out_of_date(check) and isinstance(check.get("out_of_date"), dict):
        return gate.what_moved(check["out_of_date"])
    return None


def example_to_do(root, day, cite_code, engine_ran):
    """Plain sentences for what still needs doing, in the order to do it."""
    root = Path(root)
    cite_again = "run the cite check again: python3 -m premarket cite %s" % day
    moved = out_of_date_only(root, day) if cite_code == 1 else None
    todo = []
    if not engine_ran:
        todo.append("The engine has not run on %s here yet. Run it, so its run record and evidence sheet are here: "
                    "python3 -m premarket run %s" % (day, day))
    if cite_code is None or cite_code not in (0, 1):
        todo.append("The cite check did not finish. Run it yourself and read what it says: python3 -m premarket cite %s" % day)
    elif cite_code == 1 and moved is None:
        todo.append("The cite check fails. Each problem above names its rule and its finding. Fix them, then %s." % cite_again)
    else:
        try:
            info = look(root, day)
            waiting = counts(info)
        except Exception:   # noqa: BLE001 - what waits is a courtesy: a file it cannot read must not hide the rest
            info, waiting = None, None
        if moved is not None:
            held = [draft["name"] for draft in info["drafts"] if draft["problems"]] if info else []
            todo.append("The cite check says the findings are out of date, not wrong: the example was written before a setting moved "
                        "(%s). %s Running the agent again brings the findings up to date." % (
                            moved, "Held until then: %s. The other drafts can be decided." % ", ".join(held) if held
                            else "No draft is held for it."))
        if waiting and (waiting["drafts"] or waiting["to_confirm"]):
            todo.append("Waiting for a person: %s. Nothing was approved or confirmed for anyone. Confirm each explanation "
                        "first, then read each draft in full and decide it under your own name, in the app. "
                        "`./pm review` lists them." % waiting_text(waiting))
    if day == PRACTICE and not (root / "evals" / "golden" / ("%s.agent.json" % day)).is_file():
        todo.append("Nobody has written the expected findings yet. Write them in the app before you read these findings: "
                    "a key written from a finished run tests nothing.")
    return todo


def reference_line(root, day, folder):
    """One sentence on how the example run just loaded scores against the day's reference answer (evals/reference), with no model."""
    from premarket.days import score
    try:
        findings = parse_json((folder / "findings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "The findings of the example could not be read, so it was not scored against the reference answer."
    scored = score.score_against_reference(root, day, findings)
    if scored is None:
        return "There is no reference answer for %s (evals/reference/%s.agent.json), so the example was not scored." % (day, day)
    tally, short = scored
    if short:
        return "The example does NOT score in full against the reference answer: %s." % ", ".join(short)
    return "The example scores in full against the reference answer (evals/reference/%s.agent.json): %s with the right " \
           "outcome and owner." % (day, plural(tally["findings_total"], "finding"))


def command_example(root, day, yes=False, now=None):
    """Load the finished example run of a day into runs/<day>/. Returns 0 when it did, 1 when it refused, 2 for a bad day."""
    root = Path(root)
    if not DAY_NAME.fullmatch(day):
        print("A day name has only letters, digits and underscores. %r is not one." % day, file=sys.stderr)
        return 2
    outputs = example_outputs(root, day)
    if "findings.json" not in outputs:
        days = days_with_an_example(root)
        print("There is no finished example run for %s in docs/example-runs/.%s" % (
            day, " Days that have one: %s." % ", ".join(days) if days else ""), file=sys.stderr)
        return 2
    if not (root / "inputs" / day).is_dir():
        print("inputs/%s is missing, so the cite check has nothing to check the findings against." % day, file=sys.stderr)
        return 2
    folder = root / "runs" / day
    quiet = seconds_since_the_agent_acted(root, now)
    if quiet is not None and quiet < AGENT_QUIET_SECONDS:
        print("An agent looks busy: the guard hook logged one of its calls %d seconds ago. Nothing was copied." % max(0, int(quiet)))
        print("Stop the agent first (Esc in Claude Code). It counts as stopped once %d seconds pass with no new call, so "
              "run this again in about %d seconds." % (AGENT_QUIET_SECONDS, int(math.ceil(AGENT_QUIET_SECONDS - quiet))))
        return 1
    held = [name for name in DECISION_FILES if holds_a_decision(folder / name)]
    if held:
        print("A person has already decided something on %s (%s in runs/%s/). Loading the example would change the text those "
              "decisions were made on, and a decision is never overwritten. Nothing was copied." % (day, ", ".join(held), day))
        print("To load the example anyway, the run has to be cleared first: `python3 -m premarket lab workshop --yes` puts the "
              "workshop back to its start and clears everything in runs/.")
        return 1
    would_replace = [rel for rel, source in outputs.items()
                     if (folder / rel).is_file() and (folder / rel).read_bytes() != source.read_bytes()]
    if would_replace and not yes:
        print("These files are already in runs/%s/ and differ from the example:" % day)
        for rel in would_replace:
            print("  %s" % rel)
        print("They are the agent's own work from an earlier run. Nothing was copied. Run again with --yes to replace them "
              "with the example.")
        return 1
    if quiet is None:
        print("Note: the guard hook's log (runs/.activity.jsonl) has no calls in it, so I cannot tell whether an agent is "
              "working. If one is, stop it first.")
    for rel, source in outputs.items():
        target = folder / rel
        try:
            data = source.read_bytes()
            if target.is_file() and target.read_bytes() == data:
                print("already in place  runs/%s/%s" % (day, rel))
                continue
            existed = target.exists()
            target.parent.mkdir(parents=True, exist_ok=True)
            write_bytes(target, data)
        except OSError as problem:
            print("Could not write runs/%s/%s: %s. The files after it were not copied." % (
                day, rel, problem.strerror or type(problem).__name__), file=sys.stderr)
            return 1
        print("%s  runs/%s/%s" % ("replaced" if existed else "copied", day, rel))
    drafts = folder / "drafts"
    left = sorted(path.name for path in drafts.glob("*.md") if "drafts/" + path.name not in outputs) if drafts.is_dir() else []
    if left:
        print("Drafts that were there before and are not in the example, left alone: %s. There is one draft per owner, "
              "so remove any that no finding needs." % ", ".join(left))
    staleness.keep_example_settings(Path(root).joinpath(*EXAMPLE_FOLDER) / day, folder)    # the settings it was written under
    print("Left as it was: the run record, everything else the engine wrote, and every decision. The example's own "
          "approvals.json and confirmations.json are never copied. The cite check below rebuilds the evidence sheet from "
          "the inputs, as it always does.")
    print()
    print("Running: python3 -m premarket cite %s" % day)
    code, text = run_cite_check(root, day)
    print(text)
    print()
    print(reference_line(root, day, folder))
    todo = example_to_do(root, day, code, (folder / "run.json").is_file())
    if todo:
        print("What still needs doing")
        for number, sentence in enumerate(todo, start=1):
            print("  %d. %s" % (number, sentence))
    else:
        print("Nothing else needs doing here.")
    return 0 if code in (0, 1) else 1


def command_lab(args):
    root = Path(args.root)
    if not (root / WORKSHOP / "workshop.json").is_file():
        print("%s/workshop.json not found under %s." % (WORKSHOP, root), file=sys.stderr)
        return 2
    if args.action == "workshop":
        return command_workshop(root, args.yes)
    if args.action == "example":
        return command_example(root, args.target or PRACTICE, args.yes)
    if args.target is None:
        print("`lab %s` needs a chapter number." % args.action, file=sys.stderr)
        return 2
    if args.action == "unbuild":
        return command_unbuild(root, args.target, args.yes)
    return command_solve(root, args.target, args.yes)
