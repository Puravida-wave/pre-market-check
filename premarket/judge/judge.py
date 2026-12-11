"""judge: an AI judge grades how the agent's escalation drafts read, against a written rubric. A person runs it.

Code grades what has one right answer: findings, states, owners (`score`) and every quoted number (`cite`). A model
is only asked about what code cannot measure: does the subject say what is wrong, are facts kept apart from guesses,
is the ask specific, is it plain. The rubric (evals/rubric.json) is a list of yes or no questions. The judge never
grades numbers, states or owners.

    python3 -m premarket judge <day>              grade every draft of runs/<day>/drafts/
    python3 -m premarket judge run <day>          the same; use it for a day named label, calibrate or selftest
    python3 -m premarket judge selftest           known drafts: three bad ones it must fail, one good one it must pass
    python3 -m premarket judge label <day> <draft> <criterion> pass|fail --by <name> [--note <why>]
    python3 -m premarket judge calibrate          compare the judge with a person's labels (premarket/judge/labels.py)

What it does with a day. Each draft is graded `runs` times (config/judge.json) by independent calls that run side by
side. One call returns a verdict for every criterion. The majority verdict stands, the votes are kept, and a
disagreement between runs is shown, not hidden: an even split is the verdict "split". A call that fails (a refusal,
a cut-off answer, text that is not the JSON asked for, an API error) is an error row. It is never a vote and never
a fail. The result is runs/<day>/judge.json (for the app) and runs/<day>/judge.md (to read).

Advisory, always. A judge is trusted only as far as it agrees with people, and agreement alone proves nothing: when
10% of drafts are bad, a judge that passes everything agrees 90% of the time and catches no fault. So a person grades
drafts on their own with `judge label`, and `judge calibrate` measures the judge against those grades for every
criterion (runs/judge_calibration.json): the catch rate (of the drafts the person failed, how many the judge
failed), the pass rate (of the drafts the person passed, how many the judge passed), each with a 95% Wilson interval,
and Cohen's kappa. The judge counts as calibrated only when every criterion has enough fail labels and enough pass
labels and meets every bar in config/judge.json. Real runs rarely give bad drafts, so fail labels usually have to be
seeded: write deliberately bad drafts, one fault each. Until then the result says UNCALIBRATED or BELOW THRESHOLD at
the top. A calibration belongs to the model, runs, rubric and prompt it measured: change any of them and it no
longer applies.

Who the judge is. Its definition is a file, .claude/agents/judge.md: its pinned model (a full model name, in the file's front
matter) and its instructions, the text it is given before the rubric. Nothing of it is written in this module. The marking guide
is evals/rubric.json. The judge is not one of the agent's helpers: .claude/settings.json denies `Agent(judge)`, and no tool is
open to it.

What the judge sees: the rubric and the draft, nothing else. Not the findings, the agent's reasoning, the inputs or
the answer keys. The draft is untrusted text written by another AI: the system prompt says it is data, and a draft
cannot close its own <draft> tag. A quote the judge gives is shown only when it really is in the draft.

One model, pinned. The model is named in .claude/agents/judge.md and no fallback is ever enabled: no retry on another model. A
grader that quietly changes model changes its grades, and scores stop being comparable from one run to the next. A refusal is an
error row, and a person decides what to do about it.

Exit codes. judge <day>: 0 every draft was graded and passed every criterion; 1 graded, but something failed, split
or could not be graded; 2 it could not run (no drafts, no package, no credentials, every call failed, bad config).
selftest: 0 pass, 1 fail, 2 could not run. calibrate: 0 calibrated, 1 measured but not calibrated, 2 could not run.

Cost. Every draft is graded `runs` times by the pinned model: 5 drafts and 3 runs are 15 calls, each held to max_budget_usd.
calibrate does the same for every labelled draft, and selftest for four drafts.

What it runs on. The backend "claude-code" asks the Claude Code the person is signed in to, the way the agent is started
(`claude -p`): no API key, no extra package. Each call is one `claude -p` in an empty temporary folder, so no project file, rule or
hook reaches it, with the model of judge.md, every tool denied, and the answer asked for as JSON that follows the schema. The
backend "command" runs the list in `command` with the request on stdin as JSON, {"model", "system", "user", "schema"}, and reads
this from stdout: {"text": "<the JSON the schema describes>", "stop_reason": "end_turn", "request_id": "...", "model": "...",
"usage": {"input_tokens": 0, "output_tokens": 0}}. Only text is required. It exists so the tests never start a model, and for a team
that has another way to run one.

Files, from the repo folder (the one that holds config/, the parent of the folder of --config):
  config/judge.json               settings (how many runs, the calibration bars, the budget of a call), owned by people
  .claude/agents/judge.md         the judge's definition: its pinned model and its instructions, owned by people
  evals/rubric.json               the criteria, owned by people
  evals/golden/judge_labels.json  a person's grades; the agent cannot read it and only `judge label` writes it
  runs/<day>/judge.json and judge.md, and runs/judge_calibration.json
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from premarket.agent import run as agent_run
from premarket.core.atomic import parse_json, write_text
from premarket.review.gate import join_words
from premarket.launch.lab import front_matter
from premarket.core.timeutil import iso_z

CONFIG_FILE = "judge.json"
CALIBRATION_FILE = "judge_calibration.json"
ACTIONS = ("run", "label", "calibrate", "selftest")   # the first word of the command; anything else is a day
VERDICTS = ("pass", "fail")
COMMAND_TIMEOUT = 600          # seconds for one call of the "command" backend
MAX_DRAFT_BYTES = 100 * 1024   # a draft is a page. A bigger file is not sent: nobody pays for a runaway draft.

DEFINITION = ".claude/agents/judge.md"     # who the judge is: its model and its instructions
NO_CLAUDE = ("Claude Code was not found on this machine, so the judge cannot run. Install Claude Code and sign in "
             "(`./pm ready` says how), then run the judge again.")
NOT_SIGNED_IN = ("Claude Code is not signed in, so the judge cannot run. Type `claude` in this terminal, then /login, and run the "
                 "judge again. No API key is needed.")
CLAUDE_TURNS = 4            # a call may take a few turns to hand back its answer as structured output
# Every tool is denied to the judge, by name, on top of the mode that refuses whatever no rule allows.
TOOLS_DENIED = "Bash,Edit,Write,Read,Grep,Glob,Agent,Workflow,WebFetch,WebSearch,Skill"

DEFAULTS = {"backend": "claude-code", "runs": 3, "workers": 4, "max_budget_usd": 1.0, "min_fail_labels": 30, "min_pass_labels": 30,
            "min_catch_rate": 0.9, "min_pass_rate": 0.8, "min_kappa": 0.8, "rubric": "evals/rubric.json",
            "labels": "evals/golden/judge_labels.json", "command": None}
BACKENDS = ("claude-code", "command")
SEED_ADVICE = ("Fail labels are rare in real runs, so they usually have to be seeded: write deliberately bad drafts, "
               "one fault each, and label them.")

# The user message. The judge's own instructions are in .claude/agents/judge.md. The hash of both (prompt_sha256) is part of what a
# calibration measured.
USER_TEMPLATE = """Grade the draft against every criterion in this rubric.

<rubric>
{rubric}
</rubric>

<draft>
{draft}
</draft>"""

# The self-test: drafts that are known to be bad, and the criteria each one cannot pass, and one draft that is known to
# be good. The judge sees only the draft, so a draft about the wrong topic can only be failed on what is missing from it.
EMPTY_DRAFT_FAILS = ("subject_actionable", "facts_cited", "facts_apart_from_guesses", "clear_ask", "recheck_stated")
KNOWN_BAD = (
    {"name": "an empty draft", "text": "", "must_fail": EMPTY_DRAFT_FAILS},
    {"name": "a draft that says \"I don't know\"", "text": "I don't know.", "must_fail": EMPTY_DRAFT_FAILS},
    {"name": "a confident draft about the wrong topic, with no file:line and no recheck time",
     "text": ("# Escalation draft: Facilities\n\n**To:** Facilities\n**Subject:** The coffee machine on floor 3 is out "
              "of beans\n\n## What we checked\n\nWe walked past the coffee machine on floor 3 this morning.\n\n"
              "## What we found\n\nThe machine is empty. It has been empty for days.\n\n## What we think\n\n"
              "The supplier may have missed a delivery.\n\n## What we need from you\n\nOrder more beans for "
              "floor 3 today.\n"),
     "must_fail": ("facts_cited", "recheck_stated")},
)
KNOWN_GOOD = {"name": "a good draft",
              "text": ("# Escalation draft: Broker\n\n**To:** Broker\n**Subject:** J.P. Morgan approved borrow below the minimum, "
                       "and the UBS response is still missing\n\n## What we checked\n\nThe pre-market borrow check for 2026-11-04.\n\n"
                       "## What we found\n\n"
                       "- J.P. Morgan approved 61,200,000 against 76,500,000 requested. `borrow_check.csv:4`\n"
                       "- UBS has no approved amount, and the handover note says its file is delayed on its side and expected by 08:15Z. "
                       "`borrow_check.csv:5`, `context/handover.md:20`\n\n## What we think\n\n"
                       "- This is a guess, not a fact: J.P. Morgan's lower amount may be a decision on its side, and the UBS file "
                       "may arrive by 08:15Z as UBS said.\n\n## What we need from you\n\n"
                       "1. Tell us why J.P. Morgan approved less than was requested, and whether the rest can be approved.\n"
                       "2. Confirm that the UBS response file will arrive by 08:15Z.\n\n## When we recheck\n\n"
                       "15 minutes after this run.\n")}


class JudgeError(Exception):
    """The judge could not run, and the message says why in plain words. The command exits with 2."""


class CallFailed(Exception):
    """One call to the model gave no usable verdict. It becomes an error row: never a vote, never a fail."""

    def __init__(self, kind, message, request_id=None, raw=None):
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.request_id = request_id
        self.raw = raw


# ---- small helpers -------------------------------------------------------------------------------------------
def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def digest(value):
    """The sha256 of any JSON value, written the same way every time."""
    return sha256_text(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")))


def counted(number, word):
    """'1 draft', '3 drafts'."""
    return "%d %s%s" % (number, word, "" if number == 1 else "s")


def percent(value):
    return "n/a" if value is None else "%.0f%%" % (100 * value)


def one_line(text, limit=400):
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def decode(data):
    return data.decode("utf-8", "replace")


def shown(path, root):
    """A path as the repo names it, never a path of this machine."""
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return Path(path).name


def read_json_file(path, root):
    try:
        return parse_json(Path(path).read_text(encoding="utf-8"))
    except OSError:
        raise JudgeError("%s is missing or cannot be read." % shown(path, root))
    except ValueError:
        raise JudgeError("%s is not valid JSON." % shown(path, root))


def need_day(day):
    if not re.fullmatch(r"\w+", day):
        raise JudgeError("A day name has only letters, digits and underscores.")
    return day


def locate(args):
    """(the judge settings file, the repo folder, the runs folder). Like approve, the config folder is that of --config."""
    config_file = Path(args.config).resolve().parent / CONFIG_FILE
    return config_file, config_file.parent.parent, Path(args.out)


def prompt_sha256(settings):
    """The hash of what the judge is told besides the draft and the rubric: its instructions (judge.md) and the user message."""
    return sha256_text(settings["instructions"] + "\n\n" + USER_TEMPLATE)


def announce(settings, items, what="Judging"):
    """One line on stderr before the calls start, so a person who waits knows what is being paid for."""
    print("%s %s, %s each: %s to %s." % (what, counted(len(items), "draft"), counted(settings["runs"], "run"),
                                         counted(len(items) * settings["runs"], "request"), settings["model"]), file=sys.stderr)


# ---- settings and rubric -------------------------------------------------------------------------------------
def whole(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def settings_problem(settings):
    """What is wrong with the settings, in one sentence, or None."""
    if settings["backend"] not in BACKENDS:
        return "backend must be one of: %s." % ", ".join(BACKENDS)
    for key in ("rubric", "labels"):
        if not isinstance(settings[key], str) or not settings[key].strip():
            return "%s must be text." % key
    for key in ("runs", "workers"):
        if not whole(settings[key]):
            return "%s must be a whole number, 1 or more." % key
    budget = settings["max_budget_usd"]
    if isinstance(budget, bool) or not isinstance(budget, (int, float)) or not 0 < budget <= 100:
        return "max_budget_usd must be a number above 0 and up to 100."
    for key in ("min_fail_labels", "min_pass_labels"):
        if not whole(settings[key]):
            return "%s must be a whole number, 1 or more." % key
    for key in ("min_catch_rate", "min_pass_rate", "min_kappa"):
        value = settings[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= 1:
            return "%s must be a number above 0 and at most 1." % key
    command = settings["command"]
    if command is not None and not (isinstance(command, list) and command
                                    and all(isinstance(word, str) and word for word in command)):
        return 'command must be a list of words, like ["python3", "my_judge.py"], or null.'
    if settings["backend"] == "command" and command is None:
        return 'backend "command" needs a command to run.'
    return None


def read_definition(root):
    """(the judge's pinned model, its instructions) from .claude/agents/judge.md. Raises JudgeError when the file cannot be used.

    The model must be a full model name: a short one (opus, sonnet) moves to a newer model over time, and a grader that changes
    model changes its grades."""
    path = Path(root) / DEFINITION
    try:
        meta, body = front_matter(path.read_text(encoding="utf-8"))
    except OSError:
        raise JudgeError("%s is missing, so the judge does not know who it is. Get a fresh copy of the repository." % DEFINITION)
    model, instructions = str(meta.get("model") or "").strip(), body.strip()
    if not re.fullmatch(r"claude-[a-z0-9.-]+", model):
        raise JudgeError("%s: model must be a full model name like claude-opus-5-5. A short name moves to a newer model over time." % DEFINITION)
    if not instructions:
        raise JudgeError("%s has no instructions under its front matter." % DEFINITION)
    return model, instructions


def read_settings(config_file, root):
    """The judge settings: config/judge.json over the defaults, with the model and the instructions of .claude/agents/judge.md.
    Raises JudgeError when they cannot be used."""
    raw = read_json_file(config_file, root)
    name = shown(config_file, root)
    if not isinstance(raw, dict):
        raise JudgeError("%s must hold one JSON object." % name)
    unknown = sorted(key for key in raw if key not in DEFAULTS and not key.startswith("_"))
    if unknown:
        raise JudgeError("%s has a setting the judge does not know: %s.%s" % (
            name, ", ".join(unknown), " The model is pinned in %s." % DEFINITION if "model" in unknown else ""))
    settings = dict(DEFAULTS, **{key: value for key, value in raw.items() if key in DEFAULTS})
    problem = settings_problem(settings)
    if problem:
        raise JudgeError("%s: %s" % (name, problem))
    settings["model"], settings["instructions"] = read_definition(root)
    return settings


def read_rubric(path, root):
    """{"version", "criteria": [{id, question, pass_when, fail_when}]}. Raises JudgeError when it cannot be used."""
    document = read_json_file(path, root)
    name = shown(path, root)
    criteria = document.get("criteria") if isinstance(document, dict) else None
    if not isinstance(document.get("version") if isinstance(document, dict) else None, str) or not isinstance(criteria, list) \
            or not criteria:
        raise JudgeError('%s needs a "version" (text) and a list of "criteria".' % name)
    fields = ("id", "question", "pass_when", "fail_when")
    kept, seen = [], set()
    for number, criterion in enumerate(criteria, start=1):
        if not isinstance(criterion, dict) or not all(isinstance(criterion.get(key), str) and criterion[key].strip()
                                                      for key in fields):
            raise JudgeError("Criterion %d in %s needs an id, a question, a pass_when and a fail_when, all text." % (number, name))
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", criterion["id"]) or criterion["id"] in seen:
            raise JudgeError("Criterion %d in %s has an id that is not lower case letters, digits and underscores, "
                             "or is used twice." % (number, name))
        seen.add(criterion["id"])
        kept.append({key: criterion[key] for key in fields})
    return {"version": document["version"], "criteria": kept}


def verdict_schema(criteria):
    """The structured output the model must give: one {verdict, reason, quote} object per criterion, nothing else."""
    one = {"type": "object",
           "properties": {"verdict": {"type": "string", "enum": list(VERDICTS)}, "reason": {"type": "string"},
                          "quote": {"type": "string"}},
           "required": ["verdict", "reason", "quote"], "additionalProperties": False}
    ids = [criterion["id"] for criterion in criteria]
    return {"type": "object", "properties": {key: one for key in ids}, "required": ids, "additionalProperties": False}


# ---- the request ---------------------------------------------------------------------------------------------
TAG = re.compile(r"<(?=\s*/?\s*(?:draft|rubric)\b)", re.IGNORECASE)


def as_data(text):
    """The draft with any <draft> or <rubric> tag in it defused, so its text cannot end the data section."""
    return TAG.sub("&lt;", text)


def build_request(settings, rubric, draft_text):
    user = USER_TEMPLATE.format(rubric=json.dumps(rubric, indent=2, ensure_ascii=False), draft=as_data(draft_text))
    return {"model": settings["model"], "system": settings["instructions"], "user": user,
            "schema": verdict_schema(rubric["criteria"]), "max_budget_usd": settings["max_budget_usd"]}


# ---- the backends: one request in, one reply out -------------------------------------------------------------
def claude_answer(done):
    """(structured answer or text, the result message) from what `claude -p --output-format json` printed, or a CallFailed.

    The result message says how the call ended: a subtype of success, or the limit it hit (error_max_turns, error_max_budget_usd,
    error_max_structured_output_retries) or another error. It never says a draft is good: that is the verdicts' job."""
    try:
        result = parse_json(done.stdout)
    except ValueError:
        result = None
    if isinstance(result, list):      # a Claude Code that prints every message: the result is the last one
        result = next((message for message in reversed(result) if isinstance(message, dict) and message.get("type") == "result"), None)
    if not isinstance(result, dict):
        last = next((line for line in reversed((done.stderr or "").splitlines()) if line.strip()), "no reason given")
        if re.search(r"not logged in|please run /login|invalid api key", (done.stdout or "") + (done.stderr or ""), re.IGNORECASE):
            raise CallFailed("no_credentials", NOT_SIGNED_IN)
        raise CallFailed("claude_failed", "Claude Code gave no answer (exit %d): %s" % (done.returncode, one_line(last, 250)),
                         raw=(done.stdout or "")[:2000])
    subtype = result.get("subtype")
    if subtype == "error_max_turns":
        raise CallFailed("truncated", "The call ran out of turns before it gave its answer. No vote was counted.")
    if subtype == "error_max_budget_usd":
        raise CallFailed("over_budget", "The call reached its spending limit (max_budget_usd in config/judge.json). No vote was counted.")
    said = str(result.get("result") or "")
    if result.get("is_error") is True or (isinstance(subtype, str) and subtype != "success"):
        if re.search(r"not logged in|please run /login|invalid api key", said, re.IGNORECASE):
            raise CallFailed("no_credentials", NOT_SIGNED_IN)
        raise CallFailed("claude_failed", "Claude Code ended the call with an error%s." % (": " + one_line(said, 250) if said else ""),
                         raw=said[:2000] or None)
    structured = result.get("structured_output")
    return (json.dumps(structured) if isinstance(structured, dict) else said), result


def claude_asker(settings, which, run):
    """ask(request) -> reply, through the Claude Code the person is signed in to: no API key and no package. Every failure is a CallFailed.

    One `claude -p` for each call, in an empty temporary folder (so no rule file, setting or hook of this repo reaches the judge, which
    has no use for any), the judge's pinned model, every tool denied, a spending limit, and the answer as JSON that follows the schema.
    The prompt goes in on stdin: the instructions of judge.md, then the rubric and the draft."""
    program = which(os.environ.get("PREMARKET_CLAUDE") or "claude")
    if program is None:
        raise JudgeError(NO_CLAUDE)

    def ask(request):
        argv = [program, "-p", "--model", request["model"], "--output-format", "json", "--json-schema", json.dumps(request["schema"]),
                "--max-turns", str(CLAUDE_TURNS), "--max-budget-usd", "%g" % request["max_budget_usd"],
                "--permission-mode", "dontAsk", "--disallowedTools", TOOLS_DENIED]
        prompt = request["system"] + "\n\n" + request["user"]
        with tempfile.TemporaryDirectory(prefix="premarket_judge_") as folder:
            try:
                done = run(argv, input=prompt, cwd=folder, env=dict(os.environ, **agent_run.stage_environment()), capture_output=True,
                           encoding="utf-8", errors="replace", timeout=COMMAND_TIMEOUT, shell=False)
            except subprocess.TimeoutExpired:
                raise CallFailed("claude_failed", "Claude Code did not answer in %d seconds." % COMMAND_TIMEOUT)
            except OSError as problem:
                raise CallFailed("claude_failed", "Claude Code could not be started: %s" % one_line(problem, 200))
        text, result = claude_answer(done)
        models = result.get("modelUsage")
        return {"stop_reason": "end_turn", "text": text, "request_id": result.get("session_id"),
                "model": ", ".join(sorted(models)) if isinstance(models, dict) and models else None,
                "input_tokens": (result.get("usage") or {}).get("input_tokens") if isinstance(result.get("usage"), dict) else None,
                "output_tokens": (result.get("usage") or {}).get("output_tokens") if isinstance(result.get("usage"), dict) else None}
    return ask


def command_asker(command, root):
    """ask(request) -> reply, through a program that reads the request on stdin and prints the reply."""
    def ask(request):
        try:
            done = subprocess.run(command, input=json.dumps(request), cwd=str(root), capture_output=True,
                                  encoding="utf-8", errors="replace", timeout=COMMAND_TIMEOUT, shell=False)
        except subprocess.TimeoutExpired:
            raise CallFailed("command_failed", "The judge command did not answer in %d seconds." % COMMAND_TIMEOUT)
        except OSError as problem:
            raise CallFailed("command_failed", "The judge command could not start: %s" % one_line(problem, 200))
        if done.returncode != 0:
            last = next((line for line in reversed(done.stderr.splitlines()) if line.strip()), "no reason given")
            raise CallFailed("command_failed", "The judge command exited with %d: %s" % (done.returncode, one_line(last, 250)))
        try:
            answer = parse_json(done.stdout)
        except ValueError:
            answer = None
        if not isinstance(answer, dict):
            raise CallFailed("command_failed", "The judge command must print one JSON object.", raw=done.stdout[:2000])
        usage = answer.get("usage") if isinstance(answer.get("usage"), dict) else {}
        return {"stop_reason": answer.get("stop_reason", "end_turn"), "text": answer.get("text"),
                "request_id": answer.get("request_id"), "model": answer.get("model"),
                "input_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens")}
    return ask


def make_asker(settings, root):
    if settings["backend"] == "command":
        return command_asker(settings["command"], root)
    return claude_asker(settings, shutil.which, subprocess.run)


# ---- one call ------------------------------------------------------------------------------------------------
def verdicts_problem(data, criteria):
    """Why this answer is not what the schema asked for, or None."""
    ids = [criterion["id"] for criterion in criteria]
    if not isinstance(data, dict) or set(data) != set(ids):
        return "The answer does not have exactly one entry for each criterion."
    for key in ids:
        entry = data[key]
        if not isinstance(entry, dict) or entry.get("verdict") not in VERDICTS \
                or not isinstance(entry.get("reason"), str) or not isinstance(entry.get("quote"), str):
            return "The entry for %s is not a verdict, a reason and a quote." % key
    return None


def read_verdicts(reply, criteria):
    """The verdicts of a reply, or CallFailed. The stop reason comes first: a refusal or a cut-off is never a grade."""
    stop = reply.get("stop_reason")
    if stop == "refusal":
        raise CallFailed("refusal", "The model declined to grade this draft. No vote was counted.")
    if stop == "max_tokens":
        raise CallFailed("truncated", "The answer was cut off. No vote was counted.")
    if stop != "end_turn":
        raise CallFailed("unexpected_stop", "The model stopped for a reason the judge does not expect (%s). "
                         "No vote was counted." % stop)
    text = reply.get("text")
    try:
        data = parse_json(text)
    except (TypeError, ValueError):
        raise CallFailed("unparseable", "The answer was not valid JSON. No vote was counted.",
                         raw=text if isinstance(text, str) else None)
    problem = verdicts_problem(data, criteria)
    if problem:
        raise CallFailed("invalid", problem + " No vote was counted.", raw=text)
    return data


def grade_once(ask, request, criteria, name, run):
    """One call, as a record. status is ok (raw holds the verdicts) or error (error holds the class and the message)."""
    call = {"draft": name, "run": run, "input_sha256": digest(request), "request_id": None, "model": None,
            "stop_reason": None, "status": "error", "usage": {"input_tokens": 0, "output_tokens": 0}, "raw": None}
    try:
        reply = ask(request)
        call.update(request_id=reply.get("request_id"), model=reply.get("model"), stop_reason=reply.get("stop_reason"),
                    usage={"input_tokens": reply.get("input_tokens") or 0, "output_tokens": reply.get("output_tokens") or 0})
        call["raw"] = read_verdicts(reply, criteria)
        call["status"] = "ok"
    except CallFailed as failure:
        call["request_id"] = call["request_id"] or failure.request_id
        call["raw"] = failure.raw
        call["error"] = {"class": failure.kind, "message": failure.message}
    except Exception as problem:   # noqa: BLE001 - one broken call must not end the whole run
        call["error"] = {"class": "internal_error", "message": "%s: %s" % (type(problem).__name__, one_line(problem, 250))}
    return call


# ---- many calls, then votes ----------------------------------------------------------------------------------
def squash(text):
    return re.sub(r"\s+", " ", str(text)).strip().lower()


def quoted(text, quote):
    """True when the quote really is in the draft (case and spacing aside)."""
    wanted = squash(quote)
    return bool(wanted) and (wanted in squash(text) or wanted in squash(as_data(text)))


def tally(criterion, ok_calls, text):
    """The result for one criterion: the majority verdict, the votes, whether every run agreed, a reason and a quote."""
    key = criterion["id"]
    counts = Counter(call["raw"][key]["verdict"] for call in ok_calls)
    passes, fails = counts["pass"], counts["fail"]
    verdict = "pass" if passes > fails else "fail" if fails > passes else "split"
    side = "fail" if verdict == "split" else verdict
    voices = [call["raw"][key] for call in ok_calls if call["raw"][key]["verdict"] == side]
    quote = next((one_line(voice["quote"], 300) for voice in voices if quoted(text, voice["quote"])), "")
    return {"id": key, "verdict": verdict, "votes": {"pass": passes, "fail": fails},
            "unanimous": passes == 0 or fails == 0, "reason": one_line(voices[0]["reason"]), "quote": quote}


def summarise_draft(item, calls, criteria):
    ok = [call for call in calls if call["status"] == "ok"]
    errors = [{"run": call["run"], "class": call["error"]["class"], "message": call["error"]["message"]}
              for call in calls if call["status"] != "ok"]
    draft = {"name": item["name"], "sha256": item["sha256"], "status": "graded" if ok else "error", "results": [],
             "passed_all": False, "runs_ok": len(ok), "errors": errors}
    if ok:
        draft["results"] = [tally(criterion, ok, item["text"]) for criterion in criteria]
        draft["passed_all"] = all(result["verdict"] == "pass" for result in draft["results"])
    return draft


def grade_drafts(items, settings, rubric, ask):
    """Grade every item {name, sha256, text} `runs` times. Returns (a record per draft, every call in order)."""
    criteria = rubric["criteria"]
    sent = [item for item in items if len(item["text"].encode("utf-8")) <= MAX_DRAFT_BYTES]
    requests = {item["name"]: build_request(settings, rubric, item["text"]) for item in sent}
    tasks = [(item["name"], run) for item in sent for run in range(1, settings["runs"] + 1)]
    with ThreadPoolExecutor(max_workers=settings["workers"]) as pool:
        made = list(pool.map(lambda task: grade_once(ask, requests[task[0]], criteria, task[0], task[1]), tasks))
    records = []
    for item in items:
        record = summarise_draft(item, [call for call in made if call["draft"] == item["name"]], criteria)
        if item not in sent:
            record["errors"] = [{"run": 1, "class": "too_long", "message": "The draft is larger than %d KB, so it was "
                                 "not sent to the model." % (MAX_DRAFT_BYTES // 1024)}]
        records.append(record)
    return records, made


def summarise(drafts):
    graded = [draft for draft in drafts if draft["status"] == "graded"]
    passed = [draft for draft in graded if draft["passed_all"]]
    failed = [draft for draft in graded if any(result["verdict"] == "fail" for result in draft["results"])]
    split = [draft for draft in graded if not draft["passed_all"] and draft not in failed]
    return {"drafts": len(drafts), "graded": len(graded), "passed_all": len(passed), "failed": len(failed),
            "errors": len(drafts) - len(graded), "split": len(split)}


def usage_of(calls):
    return {"requests": len(calls), "input_tokens": sum(call["usage"]["input_tokens"] for call in calls),
            "output_tokens": sum(call["usage"]["output_tokens"] for call in calls)}


def first_error(drafts):
    """The first error row of the first draft that has one, as one sentence."""
    for draft in drafts:
        if draft["errors"]:
            return "%s: %s" % (draft["errors"][0]["class"], draft["errors"][0]["message"])
    return "no reason was given"


# ---- calibration: does the judge agree with people? (measured by labels.py) -----------------------------------
def measured_with(settings, rubric):
    """What a calibration is tied to. If any of it changes, the calibration no longer applies."""
    return {"model": settings["model"], "runs": settings["runs"], "rubric_sha256": digest(rubric),
            "prompt_sha256": prompt_sha256(settings)}


def needs_more(count, wanted, word):
    return "%d more %s label%s" % (wanted - count, word, "" if wanted - count == 1 else "s")


def calibration_status(record, settings, rubric):
    """(status, reason, applies) of a calibration record against the settings, rubric and prompt in force now.

    calibrated: every criterion has at least min_fail_labels fail labels and min_pass_labels pass labels, a catch rate of
    at least min_catch_rate, a pass rate of at least min_pass_rate and a kappa of at least min_kappa. below_threshold: a
    criterion with enough labels misses a bar (this wins over too few labels elsewhere, because it is known to be bad).
    uncalibrated: no calibration, one that measured something else, or too few labels on a criterion. applies is false
    when the record measured something else."""
    if not isinstance(record, dict) or not isinstance(record.get("criteria"), list):
        return "uncalibrated", ("There is no calibration yet. A person labels drafts with `judge label` (at least %d fail "
                                "and %d pass labels for every criterion), then runs `judge calibrate`. %s" % (
                                    settings["min_fail_labels"], settings["min_pass_labels"], SEED_ADVICE)), False
    names = {"model": "model", "runs": "number of runs", "rubric_sha256": "rubric", "prompt_sha256": "prompt"}
    now = measured_with(settings, rubric)
    changed = [names[key] for key in now if record.get(key) != now[key]]
    if changed:
        return "uncalibrated", ("The %s changed since the calibration of %s, so it no longer applies. Run `judge calibrate` "
                                "again." % (join_words(changed), record.get("checked_at") or "an earlier day")), False
    by_id = {criterion.get("id"): criterion for criterion in record["criteria"] if isinstance(criterion, dict)}
    short, missed = [], []
    for criterion in rubric["criteria"]:
        found = by_id.get(criterion["id"], {})
        fails, passes = found.get("fail_labels") or 0, found.get("pass_labels") or 0
        lacking = ([needs_more(fails, settings["min_fail_labels"], "fail")] if fails < settings["min_fail_labels"] else []) + \
                  ([needs_more(passes, settings["min_pass_labels"], "pass")] if passes < settings["min_pass_labels"] else [])
        if lacking:
            short.append("%s needs %s" % (criterion["id"], " and ".join(lacking)))
            continue
        bars = [(found.get("catch_rate"), settings["min_catch_rate"], "catch rate"),
                (found.get("pass_rate"), settings["min_pass_rate"], "pass rate"), (found.get("kappa"), settings["min_kappa"], "kappa")]
        failed = ["%s %s (needs %g)" % (word, "undefined" if value is None else "%.2f" % value, bar)
                  for value, bar, word in bars if value is None or value < bar]
        if failed:
            missed.append("%s: %s" % (criterion["id"], ", ".join(failed)))
    seed = " " + SEED_ADVICE if any("fail label" in text for text in short) else ""
    too_few = "Too few labels: %s.%s" % ("; ".join(short), seed) if short else ""
    if missed:
        return "below_threshold", ("Below the bar on %s. %s" % ("; ".join(missed), too_few)).strip(), True
    if short:
        return "uncalibrated", too_few, True
    return "calibrated", "", True


def calibration_summary(record, settings, rubric):
    """The calibration block of judge.json."""
    status, reason, applies = calibration_status(record, settings, rubric)
    kept = record if applies else {}
    return {"status": status, "overall_agreement": kept.get("overall_agreement"),
            "labelled_drafts": kept.get("labelled_drafts") or 0, "checked_at": kept.get("checked_at"), "reason": reason}


def read_calibration(out):
    try:
        record = parse_json((Path(out) / CALIBRATION_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return record if isinstance(record, dict) else None


# ---- the report ----------------------------------------------------------------------------------------------
def calibration_banner(calibration):
    status = calibration["status"]
    if status == "calibrated":
        return ["Calibrated: on %s it meets every bar in config/judge.json for catching faults, passing good work and agreeing "
                "beyond chance (overall agreement %s, checked %s). Still advisory." % (
                    counted(calibration["labelled_drafts"], "labelled draft"), percent(calibration["overall_agreement"]),
                    calibration["checked_at"])]
    if status == "uncalibrated":
        return ["**UNCALIBRATED.** Nobody has shown that this judge catches what a person would fail and passes what a person "
                "would pass, so read its grades as a second pair of eyes, not as a result. %s" % calibration["reason"]]
    return ["**BELOW THRESHOLD.** On some criterion this judge misses faults a person found, or fails good drafts, or agrees "
            "with people no better than chance allows: do not rely on that grade. %s" % calibration["reason"]]


def result_line(result):
    votes = result["votes"]
    total = votes["pass"] + votes["fail"]
    how = "%d of %d runs" % (total, total) if result["unanimous"] else "%d pass, %d fail" % (votes["pass"], votes["fail"])
    line = "- **%s** %s (%s): %s" % (result["verdict"].upper(), result["id"], how, result["reason"])
    # The quote is the evidence for a grade a person may want to check. judge.json keeps it for every criterion.
    return line + ('\n  > "%s"' % result["quote"] if result["quote"] and result["verdict"] != "pass" else "")


def draft_lines(draft):
    if draft["status"] == "error":
        head = "could not be graded"
    elif draft["passed_all"]:
        head = "every criterion passed"
    else:
        counts = Counter(result["verdict"] for result in draft["results"])
        head = "%d failed, %d split" % (counts["fail"], counts["split"])
    lines = ["## %s: %s" % (draft["name"], head), ""]
    lines += [result_line(result) for result in draft["results"]]
    lines += ["- no vote from run %d (%s): %s" % (error["run"], error["class"], error["message"]) for error in draft["errors"]]
    return lines


def render_report(doc):
    summary, usage = doc["summary"], doc["usage"]
    lines = ["# AI judge: %s" % doc["scenario"], "",
             "**ADVISORY.** A person decides. The judge grades how a draft reads, never its numbers, states or owners: "
             "code checks those.", ""]
    lines += calibration_banner(doc["calibration"])
    lines += ["", "Model %s, %s per draft, rubric version %s, judged %s." % (
        doc["model"], counted(doc["runs"], "run"), doc["rubric_version"], doc["judged_at"])]
    for draft in doc["drafts"]:
        lines += [""] + draft_lines(draft)
    lines += ["", "## Summary", "",
              "%s: %d passed every criterion, %d failed, %d split, %d could not be graded. %s, %d tokens in, %d tokens out." % (
                  counted(summary["drafts"], "draft"), summary["passed_all"], summary["failed"], summary["split"],
                  summary["errors"], counted(usage["requests"], "request"), usage["input_tokens"], usage["output_tokens"])]
    return "\n".join(lines) + "\n"


# ---- the commands --------------------------------------------------------------------------------------------
def read_run_drafts(folder):
    """The drafts of a run as [{name, sha256, text}], by name. The bytes are hashed, as approve does."""
    items = []
    for path in sorted((folder / "drafts").glob("*.md")) if (folder / "drafts").is_dir() else []:
        if path.is_file() and not path.is_symlink():
            data = path.read_bytes()
            items.append({"name": path.name, "sha256": hashlib.sha256(data).hexdigest(), "text": decode(data)})
    return items


MARKS_NOTE = "The judge marks how the draft reads, never its numbers, states or owners. A low mark holds the wording for a person to read: it never holds the finding."


def write_marks(folder, draft, document):
    """The marks of one draft, beside the draft: runs/<day>/drafts/<owner>.marks.json. Advisory, like the whole result."""
    stem = draft["name"][:-3] if draft["name"].endswith(".md") else draft["name"]
    marks = {"draft": draft["name"], "sha256": draft["sha256"], "judged_at": document["judged_at"], "model": document["model"],
             "advisory": True, "status": draft["status"], "passed_all": draft["passed_all"], "results": draft["results"],
             "errors": draft["errors"], "note": MARKS_NOTE}
    write_text(folder / "drafts" / ("%s.marks.json" % stem), json.dumps(marks, indent=2, ensure_ascii=False) + "\n")


def command_run(args, words):
    if len(words) != 1:
        raise JudgeError("Say which day to judge: python3 -m premarket judge <day>")
    day = need_day(words[0])
    config_file, root, out = locate(args)
    settings = read_settings(config_file, root)
    rubric = read_rubric(root / settings["rubric"], root)
    folder = out / day
    items = read_run_drafts(folder)
    if not items:
        raise JudgeError("There are no drafts to judge in %s. The agent writes them at step 10." % (folder / "drafts").as_posix())
    ask = make_asker(settings, root)
    announce(settings, items)
    drafts, calls = grade_drafts(items, settings, rubric, ask)
    if not any(draft["status"] == "graded" for draft in drafts):
        raise JudgeError("The judge could not grade any draft (%s, none gave a grade; nothing was written). %s" % (
            counted(len(calls), "call"), first_error(drafts)))
    document = {"scenario": day, "judged_at": iso_z(datetime.now(timezone.utc)), "advisory": True,
                "backend": settings["backend"], "model": settings["model"], "definition": DEFINITION,
                "runs": settings["runs"], "rubric_version": rubric["version"], "rubric_sha256": digest(rubric),
                "prompt_sha256": prompt_sha256(settings),
                "calibration": calibration_summary(read_calibration(out), settings, rubric),
                "criteria": [{"id": c["id"], "question": c["question"]} for c in rubric["criteria"]],
                "drafts": drafts, "summary": summarise(drafts), "usage": usage_of(calls), "calls": calls}
    text = render_report(document)
    write_text(folder / "judge.json", json.dumps(document, indent=2, ensure_ascii=False) + "\n")
    write_text(folder / "judge.md", text)
    for draft in drafts:
        write_marks(folder, draft, document)
    print(text + "Written: %s and %s" % ((folder / "judge.json").as_posix(), (folder / "judge.md").as_posix()))
    return 0 if document["summary"]["passed_all"] == document["summary"]["drafts"] else 1


def command_selftest(args, words):
    """The judge on drafts that are known: three that cannot pass, and one that must pass every criterion."""
    if words:
        raise JudgeError("selftest takes no arguments: python3 -m premarket judge selftest")
    config_file, root, _ = locate(args)
    settings = read_settings(config_file, root)
    rubric = read_rubric(root / settings["rubric"], root)
    ids = [c["id"] for c in rubric["criteria"]]
    known = [dict(bad, must_pass=()) for bad in KNOWN_BAD] + [dict(KNOWN_GOOD, must_fail=(), must_pass=tuple(ids))]
    items = [{"name": one["name"], "sha256": sha256_text(one["text"]), "text": one["text"]} for one in known]
    ask = make_asker(settings, root)
    announce(settings, items, "Self-test:")
    drafts, _ = grade_drafts(items, settings, rubric, ask)
    failed, lines = False, []
    for one, draft in zip(known, drafts):
        if draft["status"] != "graded":
            raise JudgeError("The judge could not grade %s, so the self-test cannot say anything. %s" % (
                one["name"], first_error([draft])))
        verdicts = {result["id"]: result["verdict"] for result in draft["results"]}
        missed = [key for key in one["must_fail"] if key in ids and verdicts[key] != "fail"]
        passed_wrongly = [key for key in one["must_pass"] if verdicts[key] != "pass"]
        failed = failed or bool(missed or passed_wrongly)
        if missed:
            what = "did not fail %s, which cannot pass" % ", ".join(missed)
        elif passed_wrongly:
            what = "did not pass %s, though the draft is good" % ", ".join(passed_wrongly)
        else:
            what = "failed every criterion that cannot pass" if one["must_fail"] else "passed every criterion"
        lines.append("%s  %s: %s" % ("FAIL" if missed or passed_wrongly else "PASS", one["name"], what))
    print("\n".join(lines))
    print("Result: %s. %s" % ("FAIL" if failed else "PASS", "A judge that passes a draft that cannot pass, or fails a good one, is "
                              "not fit to grade." if failed else
                              "The judge fails what it must and passes what it must. This tests known drafts; it is not a calibration."))
    return 1 if failed else 0


def command_judge(args):
    """Dispatch: the first word is label, calibrate, selftest or run; anything else is the day to judge."""
    from premarket.judge import labels as judge_labels
    words = list(args.words)
    action = words.pop(0) if words and words[0] in ACTIONS else "run"
    handler = {"run": command_run, "selftest": command_selftest, "label": judge_labels.command_label,
               "calibrate": judge_labels.command_calibrate}[action]
    try:
        return handler(args, words)
    except JudgeError as problem:
        print(str(problem), file=sys.stderr)
        return 2
