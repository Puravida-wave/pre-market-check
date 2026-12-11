"""Is this laptop ready for the session? One command, plain sentences, and one last line to send back.

    python3 -m premarket ready

It looks at the machine and the folder, not at how far the build is: the Python version, the `python3` and
`claude` commands, that Claude Code is signed in (`claude auth status`, no model call), the files, that the folder
can be written to, that the guard hook answers, that the engine runs the practice morning, and that the app's port is
free. It only looks: it does not change your files or your runs.

A person runs it, in a terminal, before the session starts. The guard hook does not let the agent run it.

It does not import the engine in this process. The engine and the hook run in child processes (premarket/launch/lab.py
starts them), so a check file with a mistake in it gives a line here, not a traceback.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import sys
import tempfile
from pathlib import Path

from premarket.agent import record as agent_record, run as agent_run, stage as agent_stage
from premarket.launch import lab as lab_module
from premarket.launch import signin
from premarket.launch.headless import ASK, hook_problem
from premarket.days.reading import pinned_clock
from premarket.core.textutil import plural

OK, NOTE, FIX = "ok", "note", "FIX"
MINIMUM_PYTHON = (3, 9)
# The oldest Claude Code that knows the models this repo pins (Claude Code docs, model configuration): Opus 5.5, the lead's, needs
# 2.1.280 and Sonnet 5.5, the helpers', needs 2.1.284. An older one rejects the model name and the run stops at once. It also
# covers what the stage's environment relies on: the limits on helpers (2.1.217) and the read-only `tools:` line of the helpers
# (2.1.119). No fallback model is set: below this version a person updates Claude Code.
MINIMUM_CLAUDE = (2, 1, 284)
INSTALL = ("Update Claude Code: type `claude update` (nothing is installed here). If that is not there, use the native installer. "
           "macOS, Linux or WSL: `curl -fsSL https://claude.ai/install.sh | bash`. Windows PowerShell: `irm https://claude.ai/install.ps1 | iex`.")
HOOK_WORKS = "The guard hook runs: it refuses a test call to the web and lets the engine through."
# The guard stops adding lines to runs/.activity.jsonl at this size (.claude/hooks/guard.py ACTIVITY_MAX_BYTES, which a test keeps equal).
# The stop check learns what a run wrote from that log, so it holds every run once the log is full: `ready` says so before then.
ACTIVITY_LOG_LIMIT = 20 * 1024 * 1024
ACTIVITY_LOG_WARN = 0.8

# What a copy of the repo must hold. A folder copied without its hidden files loses .claude/, and with it the wall.
NEEDED = ("agent.json", "workflow.json", "CLAUDE.md", "config/thresholds.json", "config/routing.json",
          "inputs/%s" % lab_module.PRACTICE, "workshop/workshop.json", "evals/golden",
          ".claude/settings.json", ".claude/hooks/guard.py", ".claude/hooks/stop.py", ".claude/skills/premarket-run/SKILL.md",
          ".claude/agents/judge.md", "config/flags.json", "practice-web/dist/index.html")

def dotted(version):
    return "%d.%d.%d" % tuple(version[:3])


# ---- the checks: each returns (level, a sentence for the person, a few words for the last line) ------------
def check_python(version=None):
    version = tuple((version or sys.version_info)[:3])
    text = "Python " + dotted(version)
    if version[:2] < MINIMUM_PYTHON:
        return FIX, "This is %s. The program needs Python %d.%d or later." % ((text,) + MINIMUM_PYTHON), text
    return OK, text + ".", text


def check_python3_command(found, version):
    """found: where `python3` is on the PATH, or None. version: what it says when started, or None."""
    why = "The guides call it, and so does the guard hook: without it the hook cannot start, so it blocks nothing."
    if not found:
        return FIX, "`python3` does not answer in this terminal. %s %s" % (why, ASK), ""
    if version is None:
        return FIX, ("`python3` is on this terminal's PATH but does not start Python. On Windows that is usually "
                     "the Microsoft Store shortcut. %s %s" % (why, ASK)), ""
    if tuple(version[:2]) < MINIMUM_PYTHON:
        return FIX, ("`python3` starts Python %s. The program needs Python %d.%d or later. %s"
                     % ((dotted(version),) + MINIMUM_PYTHON + (ASK,))), ""
    return OK, "`python3` answers in this terminal: Python %s." % dotted(version), ""


def claude_name(environ=None):
    return (os.environ if environ is None else environ).get("PREMARKET_CLAUDE") or "claude"


def check_claude(which=shutil.which, environ=None, show_path=False):
    """show_path: say where Claude Code is. The app does, to the person at the keyboard; the line to send back never does."""
    name = claude_name(environ)
    shown = Path(name).name or "claude"        # the name only: a full path would say where this person keeps it
    found = which(name)
    if found and show_path:
        return OK, "Claude Code is found at `%s`." % found, "Claude Code found"
    if found:
        return OK, "Claude Code answers in this terminal (`%s`)." % shown, "Claude Code found"
    return NOTE, ("`%s` does not answer in this terminal. If you use Claude Code from an editor or the desktop "
                  "app, open this folder there. The app can only start a run itself when the command answers."
                  % shown), "Claude Code not found"


def check_claude_version(program, ask=None):
    """Is the Claude Code found new enough for the pinned models? Too old is one FIX line that says to update it. ask(program)
    stands in for `claude --version`: (major, minor, patch), or None when it cannot be told (a note, not a fix)."""
    if not program:
        return OK, "Which version of Claude Code it is was not checked: it was not found above.", ""
    found = (ask or signin.claude_version)(program)
    if found is None:
        return NOTE, "Could not tell which version of Claude Code this is (`claude --version` gave no answer).", ""
    text = "Claude Code %s" % dotted(found)
    if found < MINIMUM_CLAUDE:
        return FIX, ("%s is older than %s, which the pinned models need: it would stop a run at once with an unknown model. "
                     "%s" % (text, dotted(MINIMUM_CLAUDE), INSTALL)), text
    return OK, "%s." % text, text


def check_model(root):
    """The model and the limits every run uses (the job card's "run" block), so a run does not depend on what each person has
    set for themselves, and does not go on for ever. A short model name (opus, sonnet) is a note: it moves to a newer model."""
    try:
        settings = agent_run.read_run_config(root)
    except agent_run.RunConfigError as problem:
        return FIX, str(problem), ""
    if not settings["model"].startswith("claude-"):
        return NOTE, ("The job card (agent.json) names the model `%s`, a short name that moves to a newer model over time. Put a "
                      "full name there, like %s, so every run uses the model it was tested with."
                      % (settings["model"], agent_run.DEFAULTS["model"])), "model %s" % settings["model"]
    return OK, ("Every run of the agent uses the model `%s`, whatever model each person has set in their own Claude Code, and stops at "
                "%d turns, %d minutes or $%g (the job card, agent.json)."
                % (settings["model"], settings["max_turns"], settings["max_minutes"], settings["max_budget_usd"])), "model %s" % settings["model"]


def check_stage(root):
    """Is the agent stage switched on (config/flags.json)? Off is a note: a person did it on purpose, and the checks still run."""
    reason = agent_stage.switched_off(root)
    if reason is None:
        return OK, "The agent stage is switched on (config/flags.json).", ""
    return NOTE, reason + (" A person turns it back on in config/flags.json." if reason == agent_stage.SWITCHED_OFF else ""), "agent stage off"


def megabytes(size):
    return "%d MB" % (size // (1024 * 1024))


def check_activity_log(root):
    """How full the guard's log is (runs/.activity.jsonl). A note from 80 percent, something to fix when it is full."""
    path = Path(root) / "runs" / ".activity.jsonl"
    try:
        size = path.stat().st_size
    except OSError:
        return OK, "There is no activity log yet: the guard starts one with the first call of a run.", ""
    shown = "runs/.activity.jsonl is %s of %s" % (megabytes(size), megabytes(ACTIVITY_LOG_LIMIT))
    if size >= ACTIVITY_LOG_LIMIT:
        return FIX, ("The activity log is full (%s). The guard has stopped adding to it, so the stop check can no longer see what a run "
                     "wrote and holds every run. Save the file somewhere and delete it." % shown), "activity log full"
    if size >= ACTIVITY_LOG_LIMIT * ACTIVITY_LOG_WARN:
        return NOTE, ("The activity log is nearly full (%s). When it is full the guard stops adding to it and the stop check can no "
                      "longer see what a run wrote, so it holds every run. Save the file somewhere and delete it before then." % shown), ""
    return OK, "The activity log has room (%s)." % shown, ""


def check_sdk(find=None, version=None):
    """Is the Python package of the Agent SDK here? A note either way, never a fix: `./pm agent` starts Claude Code itself and
    needs no package. Only `./pm agent --sdk` needs it. find(name) and version(name) stand in for the import system."""
    try:
        present = (find or importlib.util.find_spec)("claude_agent_sdk") is not None
    except (ImportError, ValueError):
        present = False
    if present:
        shown = (version or agent_record.sdk_version)()
        return OK, "The Python package for the Agent SDK is here%s, so `./pm agent --sdk` can start." % (
            " (version %s)" % shown if shown else ""), ""
    return NOTE, ("The Python package for the Agent SDK is not installed, so `./pm agent --sdk` will not start. `./pm agent` does "
                  "not need it. To add it: `python3 -m pip install -e \".[sdk]\"` (Python 3.10 or later)."), ""


def check_signin(program, environ=None, ask=None):
    """Can the agent run? Claude Code must be signed in, and `claude auth status` says so without a model call.

    program is where `claude` is, or None. ask(program) stands in for that command: True, False, or None when it
    cannot be told. Signed out is a fix, unless a key or a cloud account is set for the Agent SDK to use."""
    if not program:
        return OK, "Whether Claude Code is signed in was not checked: it was not found above.", ""
    names = signin.credentials_in(environ)
    status = (ask or signin.claude_signed_in)(program)
    if status is True:
        return OK, "Claude Code is signed in, so the agent can run.", "Claude Code signed in"
    if status is False:
        return (NOTE if names else FIX), signin.not_signed_in(names), "Claude Code signed out"
    return NOTE, ("Could not tell whether Claude Code is signed in (`claude auth status` gave no answer). If a run stops "
                  "with \"Not logged in\", type `claude` in this terminal, then /login."), ""


def check_files(root):
    missing = [rel for rel in NEEDED if not (Path(root) / rel).exists()]
    if missing:
        return FIX, "This folder is missing: %s. Get a fresh copy of the repository, hidden files included." % ", ".join(missing), ""
    return OK, "The folder is complete.", ""


def check_writable(root):
    try:
        handle, name = tempfile.mkstemp(prefix=".ready_", dir=str(root))
        os.close(handle)
        os.unlink(name)
    except OSError as problem:
        return FIX, ("This folder cannot be written to (%s). Move it somewhere you own, such as your home folder."
                     % (problem.strerror or "no reason given")), ""
    return OK, "You can write in this folder.", ""


def check_hook(lab, executable=None):
    problem = hook_problem(lab, executable)
    if problem:
        return FIX, problem, ""
    return OK, HOOK_WORKS, ""


def check_guard(trouble):
    """The guard hook, from the sentence headless.guard_trouble gave: None when it holds."""
    return (FIX, trouble, "") if trouble else (OK, HOOK_WORKS, "")


def check_practice(root):
    folder = Path(root) / "inputs" / lab_module.PRACTICE
    if not folder.is_dir():
        return FIX, "The practice morning (inputs/%s) is not in this folder. Get a fresh copy of the repository. %s" % (
            lab_module.PRACTICE, ASK), ""
    clock = pinned_clock(folder)
    return OK, "The practice morning is there: %s%s." % (
        plural(len(list(folder.glob("*.csv"))), "file"), ", every market judged at %s" % clock if clock else ""), ""


def check_workshop(root):
    """Is the workshop's start state in place? A chapter taken out to be built by hand (`lab unbuild`) is not a fault, and neither
    is what Step 0 writes on the job card when a person saves who they are. Only files are compared: nothing is run."""
    gaps = lab_module.changes_since_the_start(root)
    if not gaps:
        return OK, "The workshop start state is in place.", ""
    taken_out = lab_module.unbuilt_chapters(root)
    theirs = {rel for chapter in taken_out for rel in lab_module.folder_files(root, chapter["folder"])}
    if taken_out and set(gaps) <= theirs:
        named = " and ".join("%s of chapter %d" % (chapter["what"], chapter["n"]) for chapter in taken_out)
        return OK, "The workshop start state is in place, with %s taken out, to be built by hand." % named, ""
    shown =", ".join(gaps[:3]) + (" and %d more" % (len(gaps) - 3) if len(gaps) > 3 else "")
    return FIX, ("The workshop start state is not in place: %d file%s differ%s from it (%s). Ask whoever runs the session to run "
                 "`python3 -m premarket lab workshop`." % (len(gaps), "" if len(gaps) == 1 else "s", "s" if len(gaps) == 1 else "", shown)), ""


def check_engine(lab):
    evidence, problem = lab.evidence()
    if problem:
        return FIX, problem, ""
    return OK, "The engine ran the practice morning: %s." % plural(len(evidence["checks"]), "check"), ""


def check_port(is_free=None, port=None):
    # The engine itself opens no socket. The app does, so the question goes to the app's own module.
    from premarket import practice as server
    free = is_free or server.port_is_free
    port = server.DEFAULT_PORT if port is None else port
    if free(port):
        return OK, "Port %d is free for the app." % port, ""
    other = next((candidate for candidate in server.fallback_ports(port) if free(candidate)), None)
    if other is not None:   # a busy default is not a problem: the app takes the next free port by itself
        return OK, ("Port %d is busy, so the app will start on the next free port (%d now). If that is this app "
                    "already running, leave it." % (port, other)), ""
    tried = [port] + list(server.fallback_ports(port))
    return NOTE, ("Ports %d to %d are all in use. If one is this app already running, leave it. If not, start the app "
                  "with: python3 -m premarket app --port %d" % (tried[0], tried[-1], tried[-1] + 1)), ""


# ---- running them -------------------------------------------------------------------------------------
def scrub(text, root, given=None):
    """Take this machine's paths out of a sentence. People send this output to someone else."""
    folders = {str(root), os.path.realpath(str(root))} | ({str(given), os.path.abspath(str(given))} if given else set())
    for folder in sorted(folders, key=len, reverse=True):
        if len(folder) > 1:
            text = text.replace(folder + os.sep, "").replace(folder + "/", "").replace(folder, "this folder")
    home = os.path.expanduser("~")
    if len(home) > 3:
        text = text.replace(home, "~")
    return text


def collect(steps, root, given=None):
    """[(key, name, level, sentence, fact)] for the steps [(key, name, check)], each run on its own.

    A check that cannot finish is reported as something to fix: a damaged folder still gets a full report."""
    results = []
    for key, name, step in steps:
        try:
            level, sentence, fact = step()
        except Exception as problem:  # noqa: BLE001 - whatever the folder holds, the person gets every line
            level, sentence, fact = FIX, ("The check of the %s could not finish (%s). Fix the lines above first."
                                          % (name, type(problem).__name__)), ""
        results.append((key, name, level, scrub(sentence, root, given), fact))
    return results


def run_all(root, which=shutil.which, is_free=None, version=None, environ=None, probe=None, signed_in=None, claude_version=None,
            find=None):
    """[(name, level, sentence, fact)] for every check, in the order a person would fix them.

    which, probe, signed_in, claude_version and find stand in for the PATH lookup, for starting `python3`, for `claude auth status`,
    for `claude --version` and for looking up the Agent SDK's package, so tests can describe a laptop."""
    given, root = root, Path(root).resolve()     # absolute: the child processes are started inside the folder
    lab = lab_module.Lab(root)
    python3 = which("python3")
    python3_version = (probe or lab_module.python_version_of)(python3) if python3 else None
    hook_python = python3 if python3_version else None
    steps = (
        ("python", "Python version", lambda: check_python(version)),
        ("python3", "python3 command", lambda: check_python3_command(python3, python3_version)),
        ("claude", "Claude Code", lambda: check_claude(which, environ)),
        ("version", "Claude Code version", lambda: check_claude_version(which(claude_name(environ)), claude_version)),
        ("signin", "Claude sign-in", lambda: check_signin(which(claude_name(environ)), environ, signed_in)),
        ("model", "agent model", lambda: check_model(root)),
        ("sdk", "Agent SDK package", lambda: check_sdk(find)),
        ("stage", "agent stage", lambda: check_stage(root)),
        ("log", "activity log", lambda: check_activity_log(root)),
        ("files", "files", lambda: check_files(root)),
        ("write", "write access", lambda: check_writable(root)),
        ("guard", "guard hook", lambda: check_hook(lab, hook_python)),
        ("engine", "engine", lambda: check_engine(lab)),
        ("port", "app port", lambda: check_port(is_free)),
    )
    return [(name, level, sentence, fact) for _, name, level, sentence, fact in collect(steps, root, given)]


def run_quick(root, guard, which=shutil.which, environ=None, signed_in=None, claude_version=None):
    """[(key, name, level, sentence, fact)] for the checks the app's set-up screen shows. The slow ones (the engine run, the
    port) are left out. guard(root) says what is wrong with the guard hook, or None (premarket/launch/headless.py)."""
    root = Path(root).resolve()
    steps = (
        ("python", "Python version", check_python),
        ("claude", "Claude Code", lambda: check_claude(which, environ, show_path=True)),
        ("version", "Claude Code version", lambda: check_claude_version(which(claude_name(environ)), claude_version)),
        ("signin", "Claude sign-in", lambda: check_signin(which(claude_name(environ)), environ, signed_in)),
        ("model", "agent model", lambda: check_model(root)),
        ("guard", "guard hook", lambda: check_guard(guard(root))),
        ("write", "write access", lambda: check_writable(root)),
        ("practice", "practice morning", lambda: check_practice(root)),
        ("workshop", "workshop start state", lambda: check_workshop(root)),
    )
    return collect(steps, root)


def last_line(results):
    """The one line a person sends back: the verdict, what to fix, and the facts worth knowing (the Python and the Claude Code versions)."""
    to_fix = [name for name, level, _, _ in results if level == FIX]
    words = ["NOT READY", "fix: " + ", ".join(to_fix)] if to_fix else ["READY"]
    return " | ".join(words + [fact for _, _, _, fact in results if fact])


def command_ready(args, which=shutil.which, is_free=None, environ=None, probe=None, signed_in=None, claude_version=None, find=None):
    root = Path(args.root)
    results = run_all(root, which=which, is_free=is_free, environ=environ, probe=probe, signed_in=signed_in,
                      claude_version=claude_version, find=find)
    to_fix = sum(1 for _, level, _, _ in results if level == FIX)
    print("Ready check for %s" % (root.resolve().name or "this folder"))   # the name only, never the path
    print()
    for _, level, sentence, _ in results:
        print("  %-4s  %s" % (level, sentence))
    print()
    if to_fix:
        print("Fix the %s marked FIX, then run this again." % ("line" if to_fix == 1 else "%d lines" % to_fix))
    else:
        print("Nothing to fix. Next, in a second terminal: python3 -m premarket app")
    print("Send the next line to whoever runs the session:")
    print(last_line(results))
    return 1 if to_fix else 0


def main(argv=None):
    """`python3 -m premarket ready`, reached without the engine being imported (see premarket/__main__.py)."""
    parser = argparse.ArgumentParser(prog="python -m premarket ready", allow_abbrev=False,
                                     description="Is this laptop set for the session? It only looks.")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[2]),
                        help="the folder to check (default: this one)")
    return command_ready(parser.parse_args(argv))
