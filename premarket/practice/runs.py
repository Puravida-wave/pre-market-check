"""The runs: what a day's run looks like, and the commands that make it.

Reading builds one answer from the files in runs/<day>/. The commands start the real command line in a fresh
process (child.py), one at a time per day. Nothing here decides a state, a citation or a score."""
from __future__ import annotations

import hashlib

from premarket.review import board, saved
from premarket.core import people
from premarket.review.approve import DraftChanged, prepare_decision
from premarket.review.edited import text_problem
from premarket.core.names import is_placeholder, name_problem
from premarket.practice.canvas import build_data
from premarket.days.run import read_history, read_parts, run_totals, steps_of
from premarket.review.gate import (
    EntryChanged,
    NotExplained,
    approval_problems,
    explained,
    out_of_date_record,
    prepare_confirmation,
    read_for_decision,
)
from premarket.days.reading import check_rows, market_rows, read_evidence, read_json, score_lines
from premarket.practice import child
from premarket.practice.common import ApiError, PHASES, need_note, need_object, record_change
from premarket.practice.days import need_day, refuse_while_agent_works
from premarket.practice.desk import need_may, saved_person
from premarket.core.textutil import plural
from premarket.core.timeutil import clock_text


# ---- reading -----------------------------------------------------------------------------------------------
def run_at(folder, clock):
    """(run record, evidence sheet) of the newest run judged at this time of day: the current one, else an earlier one in
    history/. (None, None) when no run was judged then."""
    places = [folder] + (sorted((path for path in (folder / "history").iterdir() if path.is_dir()), reverse=True)
                         if (folder / "history").is_dir() else [])
    for place in places:
        evidence = read_evidence(place)
        if evidence is not None and evidence.get("clock_utc") == clock:
            record = read_json(place / "run.json")
            return (record if isinstance(record, dict) else None), evidence
    return None, None


def run_state(app, name, known=None, at=None):
    """The whole state of a day's run, or {"unchanged": true} when the page already has this version.

    `at` ("07:45") asks for the run judged at that time of day, when a later one (14:15) is the latest: the steps, markets, checks
    and threads are that run's, and what is not kept per run (findings, drafts, decisions) is the day's as it is now."""
    need_day(app, name)
    clock = None
    if at is not None:
        try:
            clock = clock_text(at)
        except ValueError:
            raise ApiError(400, "bad_at", "The time must be written HH:MM, like 07:45.")
    version = app.run_version(name) + ("@" + clock if clock else "")   # taken first: what is read below is at least this new
    app.watcher.note(name, version)
    if known and known == version:
        return {"unchanged": True}
    folder = app.runs / name
    with app.day_lock(name):
        if clock:
            run, evidence = run_at(folder, clock)
            if evidence is None:
                raise ApiError(404, "no_run_at", "There is no run judged at %s for %s yet. Run the checks at that time first." % (clock, name))
        else:
            run = read_json(folder / "run.json")
            run = run if isinstance(run, dict) else None
            evidence = read_evidence(folder)
        parts = read_parts(app, name, folder)
        downgrades = explained(folder)
        try:
            canvas = build_data(name, str(app.inputs), str(app.runs))
        except Exception:   # noqa: BLE001 - the canvas is a view: a run it cannot draw is still a run
            canvas = None
        steps = steps_of(app, name, run, evidence, parts)
    card, judge, path = parts["card"], parts["judge"], parts["path"]
    state = {"scenario": name, "version": version, "run": run, "steps": steps, "canvas": canvas,
             "markets": [], "checks": [], "totals": None, "threads": [], "findings": parts["findings"],
             "citation_check": parts["citation"], "drafts": parts["drafts"], "explained": downgrades, "changes": parts["changes"],
             "scorecard": {"text": card, "lines": score_lines(card)} if card is not None else None,
             "judge": judge if isinstance(judge, dict) else None,
             "path": path if isinstance(path, dict) else None, "history": read_history(folder),
             "agent": board.agent_status(folder)}      # whether the agents ran, in the block the board sends: state, reason, at, saved
    if evidence is not None:
        state["markets"] = market_rows(evidence)
        state["checks"] = check_rows(evidence)
        state["totals"] = run_totals(app, name, evidence)
        state["threads"] = evidence.get("threads") or []
    return state


# ---- the commands --------------------------------------------------------------------------------------------
def phase_for(app, name, body):
    """The phase asked for, else the phase the run on record used, else auto. cite, recheck and score must use
    the phase of the run, or they rebuild a different evidence sheet."""
    asked = body.get("phase") if isinstance(body, dict) else None
    if asked is not None:
        if asked not in PHASES:
            raise ApiError(400, "bad_phase", "The phase must be auto, pre-open or post-open.")
        return asked
    record = read_json(app.runs / name / "run.json")
    if isinstance(record, dict) and record.get("phase") in PHASES:
        return record["phase"]
    return "auto"


def optional_body(body):
    return need_object(body) if body is not None else {}


def at_arguments(body):
    """['--at', 'HH:MM'] when the request names a time of day to judge every market at, else []."""
    asked = body.get("at")
    if asked is None:
        return []
    try:
        return ["--at", clock_text(asked)]
    except ValueError:
        raise ApiError(400, "bad_at", "The time must be written HH:MM, like 07:45.")


def lines_of_run(app, name):
    """(run id, [{n, key, summary}]) from the run.json the command wrote."""
    record = read_json(app.runs / name / "run.json")
    if not isinstance(record, dict) or not isinstance(record.get("steps"), list):
        raise ApiError(409, "run_failed", "The run did not leave a record. Check the terminal where the app runs.")
    return record.get("run_id"), [{"n": step.get("n"), "key": step.get("key"), "summary": app.scrub(str(step.get("summary") or ""))}
                                  for step in record["steps"] if isinstance(step, dict)]


def checks_ran(app, name, until=6, phase="auto", at=(), heard=None):
    """Run steps 1 to `until` of a day under the day's lock, as `premarket run` does, and answer (run id, [{n, key, summary}]).
    `at` is at_arguments(...). It checks nothing before and writes no line: the caller has checked, and says what was done in its own
    words. `heard` is child.cli's own: given each line the run prints as it prints it, a step's line the moment the step is done.
    Refuses (409 `run_failed`) a run that did not finish or left no record."""
    listening = {} if heard is None else {"heard": heard}      # a caller that listens to nothing calls cli exactly as before
    with app.day_lock(name):
        code, out, err = child.cli(app, "run", name, "--until", until, "--phase", phase, *at, **listening)
        if code != 0:
            raise ApiError(409, "run_failed", "The run could not finish: %s" % child.complaint(app, out, err))
        return lines_of_run(app, name)


def run_engine(app, name, body):
    need_day(app, name)
    body = optional_body(body)
    until, phase = body.get("until", 6), body.get("phase", "auto")
    if not isinstance(until, int) or isinstance(until, bool) or not 1 <= until <= 6:
        raise ApiError(400, "bad_until", "The checks run up to step 1 to 6. Pick a whole number in that range.")
    if phase not in PHASES:
        raise ApiError(400, "bad_phase", "The phase must be auto, pre-open or post-open.")
    at = at_arguments(body)
    refuse_while_agent_works(app, name)
    run_id, lines = checks_ran(app, name, until, phase, at)
    words = ("" if phase == "auto" else " in the %s phase" % phase) + (" at %s" % at[1] if at else "")
    app.store.add("engine", "engine", "command", "ran steps 1 to %d for %s%s" % (until, name, words), scenario=name)
    return {"ok": True, "run_id": run_id, "lines": lines}


def run_cite(app, name, body):
    need_day(app, name)
    body = optional_body(body)
    refuse_while_agent_works(app, name)
    with app.day_lock(name):
        if not (app.runs / name / "findings.json").is_file():
            raise ApiError(409, "no_findings", "The agent has not written findings for this day yet, so there is nothing to check.")
        phase = phase_for(app, name, body)
        code, out, err = child.cli(app, "cite", name, "--phase", phase)
        result = read_json(app.runs / name / "citation_check.json")
        if code not in (0, 1) or not isinstance(result, dict):   # 0 passed, 1 did not pass: both leave a result
            raise ApiError(409, "cite_failed", "The citation check could not finish: %s" % child.complaint(app, out, err))
    problems = len(result.get("failures") or [])
    app.store.add("engine", "engine", "command", "checked the citations for %s: %s" % (
        name, "all hold" if code == 0 else "the findings are out of date, not wrong" if result.get("status") == "out_of_date" and not problems
        else "%d problem%s" % (problems, "" if problems == 1 else "s")), scenario=name)
    return {"ok": True, "passed": code == 0, "report": app.scrub(out.rstrip("\n")), "result": result}


def run_recheck(app, name, body):
    need_day(app, name)
    body = optional_body(body)
    at = at_arguments(body)
    refuse_while_agent_works(app, name)
    with app.day_lock(name):
        phase = phase_for(app, name, body)
        code, out, err = child.cli(app, "recheck", name, "--phase", phase, *at)
        if code != 0:
            raise ApiError(409, "recheck_failed", "The recheck could not finish: %s" % child.complaint(app, out, err))
    app.store.add("engine", "engine", "command", "rechecked %s against the run before" % name, scenario=name)
    return {"ok": True, "report": app.scrub(out.rstrip("\n"))}


def score_made(app, name, body):
    """Score a day's run against its answer key under the day's lock, as `premarket score` does, in the phase `body` asks for or the
    run used, and answer {ok, report, lines}. It checks nothing before and writes no line. Refuses (409 `score_failed`) a score that
    could not be made."""
    with app.day_lock(name):
        code, out, err = child.cli(app, "score", name, "--phase", phase_for(app, name, body))
        if code != 0:
            raise ApiError(409, "score_failed", "The score could not be made: %s" % child.complaint(app, out, err))
    return {"ok": True, "report": app.scrub(out.rstrip("\n")), "lines": score_lines(out)}


def run_score(app, name, body):
    need_day(app, name)
    body = optional_body(body)
    refuse_while_agent_works(app, name)
    answer = score_made(app, name, body)
    app.store.add("engine", "engine", "command", "scored %s against the answer keys" % name, scenario=name)
    return answer


def path_checked(app, name):
    """Check from the agent's action log whether it took the right path, under the day's lock, as `premarket path` does, and answer
    {ok, passed, report, result}. It checks nothing before and writes no line.

    Exit 0 means every line passed, 1 that a line failed; both leave path.json. 2 means no session worked on the day: 409 `path_failed`."""
    with app.day_lock(name):
        code, out, err = child.cli(app, "path", name)
        if code not in (0, 1):
            raise ApiError(409, "path_failed", "The path could not be checked: %s" % child.complaint(app, out, err))
        result = read_json(app.runs / name / "path.json")
    return {"ok": True, "passed": code == 0, "report": app.scrub(out.rstrip("\n")), "result": result if isinstance(result, dict) else None}


def path_failures(result):
    """How many lines of a path check failed."""
    return len([check for check in (result or {}).get("checks") or [] if check.get("passed") is False])


def run_path(app, name, body):
    """Check from the agent's action log whether it took the right path (premarket/review/path.py). Code only: no model, no network."""
    need_day(app, name)
    optional_body(body)
    refuse_while_agent_works(app, name)   # the log of a session still going is not finished
    answer = path_checked(app, name)
    failed = path_failures(answer["result"])
    app.store.add("engine", "engine", "command", "checked the agent's path for %s: %s" % (
        name, "every line passed" if answer["passed"] else "%d line%s failed" % (failed, "" if failed == 1 else "s")), scenario=name)
    return answer


def run_judge(app, name, body):
    """Grade the drafts of a day with the AI judge (premarket/judge/judge.py). It is advisory: it decides nothing.

    It waits on a model, so it gets a longer time than the engine. Exit 0 means every draft passed every criterion,
    1 that something failed or split or could not be graded; both leave judge.json. 2 left nothing."""
    need_day(app, name)
    optional_body(body)
    refuse_while_agent_works(app, name)
    with app.day_lock(name):
        code, out, err = child.cli(app, "judge", name, timeout=child.JUDGE_TIMEOUT)
        if code not in (0, 1):
            raise ApiError(409, "judge_failed", "The judge could not grade: %s" % child.complaint(app, out, err))
        result = read_json(app.runs / name / "judge.json")
    app.store.add("engine", "engine", "command", "ran the AI judge on %s: %s" % (
        name, "every draft passed every criterion" if code == 0 else "something failed, split or could not be graded"),
        scenario=name)
    return {"ok": True, "passed": code == 0, "report": app.scrub(out.rstrip("\n")), "result": result if isinstance(result, dict) else None}


def use_saved(app, name, body):
    """Load the saved run for a day whose live agent run failed or hit a rate limit (premarket/review/saved.py), then run the cite check
    and the path check over it, as they would run over a run of the person's own. The saved run carries one deliberate miss: the
    path check fails because the handover is quoted and was never opened (docs/example-runs/practice/README.md)."""
    need_day(app, name)
    optional_body(body)
    if not saved.has_saved_run(app.root, name):
        raise ApiError(404, "no_saved_run", saved.refusal(app.root, name))
    refuse_while_agent_works(app, name)
    with app.day_lock(name):
        problem = saved.refusal(app.root, name)
        if problem:
            raise ApiError(409, "saved_run_refused", problem)
        if not (app.runs / name / "evidence.json").is_file():   # the saved findings are checked against the evidence of today
            code, out, err = child.cli(app, "run", name)
            if code != 0:
                raise ApiError(409, "run_failed", "The checks could not run, so the saved run cannot be checked: %s" % child.complaint(app, out, err))
        loaded = saved.load_saved_run(app.root, name)
        phase = phase_for(app, name, {})
        cite_code, _, _ = child.cli(app, "cite", name, "--phase", phase)
        path_code, _, _ = child.cli(app, "path", name)
    app.store.add("engine", "engine", "command", "loaded the saved run for %s: %s" % (name, plural(len(loaded["loaded"]), "file")), scenario=name)
    return {"ok": True, "loaded": loaded["loaded"], "cite_passed": cite_code == 0, "path_passed": path_code == 0}


def need_decider(body):
    """The name a decision is recorded under: the person's own, in one line, and not a placeholder like NAME or Your name."""
    by = body.get("by")
    if not isinstance(by, str) or not by.strip():
        raise ApiError(400, "name_needed", "Type your name to record a decision. Nothing was recorded.")
    by = by.strip()
    problem = name_problem(by)
    if problem:
        raise ApiError(400, "bad_name_text", "%s. Nothing was recorded." % problem)
    if is_placeholder(by):
        raise ApiError(400, "name_needed", "Put your own name, not %s. Nothing was recorded." % by)
    return by


def record_decision(app, day, draft, who, said):
    """Check and record one person's decision on a draft: the line first, then the record. `said` is {"word": approved or rejected,
    "note", "digest" (the draft the person read), "out_of_date", "text" (the person's own version, or None)}. Raises DraftChanged, or
    ValueError when the day's decisions cannot be read; nothing is written then."""
    with prepare_decision(app.runs / day, draft, who["name"], said["word"] != "approved", said["note"], said["digest"],
                          story_at=app.story_moment("draft_decision", day), role=who.get("role"),
                          out_of_date=said["out_of_date"], edited_text=said.get("text")) as change:
        return record_change(app, change, who["name"], "decision", "%s %s. Nothing was sent." % (said["word"], draft.name), scenario=day)


def decide(app, name, body):
    """Record a person's decision on a draft. The same code as `premarket approve`. Nothing is sent."""
    need_day(app, name)
    body = need_object(body)
    by = need_decider(body)
    decision = body.get("decision")
    if decision not in ("approved", "rejected"):
        raise ApiError(400, "bad_decision", "The decision must be approved or rejected. Nothing was recorded.")
    need_may(app, by, people.APPROVE_DRAFTS, name)   # only a role that may approve drafts, and a refusal goes on the record
    who = saved_person(app, by)   # saved: need_may has said so. The record keeps the name and the role as saved
    note = body.get("note", "")
    if note is None:
        note = ""
    need_note(note)
    text = body.get("text")      # the person's own version of the draft, or None to decide on the draft as the agent wrote it
    problem = ("Your version of the draft must be text: leave it out to approve the draft as it is." if "text" in body and text is None
               else text_problem(text, decision != "approved"))
    if problem:
        raise ApiError(400, "bad_text", "%s Nothing was recorded." % problem)
    asked = body.get("draft")
    folder = app.runs / name
    drafts = {path.name: path for path in (folder / "drafts").glob("*.md") if path.is_file() and not path.is_symlink()} \
        if (folder / "drafts").is_dir() else {}
    draft = drafts.get(asked) if isinstance(asked, str) else None
    if draft is None and isinstance(asked, str):
        draft = drafts.get(asked + ".md")
    if draft is None:
        raise ApiError(404, "draft_not_found", "There is no draft with that name. Nothing was recorded.")
    shown = body.get("sha256")
    if shown is not None and not isinstance(shown, str):
        raise ApiError(400, "bad_sha256", "The digest of the draft must be text. Nothing was recorded.")
    with app.day_lock(name):
        read = read_for_decision(folder, draft.name)       # the check and the draft, each read once for this decision
        digest = hashlib.sha256(read[1]).hexdigest() if read[1] is not None else None
        if shown is not None and digest != shown.strip().lower():
            raise ApiError(409, "draft_changed", "The draft changed after you opened it. Read it again before you decide. "
                                                 "Nothing was recorded.")
        approving = decision == "approved"
        problems = approval_problems(folder, app.inputs / name, app.root / "config", draft.name, name, read,
                                     text) if approving else []
        if problems:
            raise ApiError(409, "approval_blocked", app.scrub("Not approved yet. %s You can still reject it. "
                                                              "Nothing was recorded." % " ".join(problems)))
        try:     # an approval is of the bytes read above, which are the ones the check read and the person was shown
            record = record_decision(app, name, draft, who, {
                "word": decision, "note": note.strip(), "digest": digest if approving else shown,
                "out_of_date": out_of_date_record(read[0]) if approving else None, "text": text})
        except DraftChanged:
            raise ApiError(409, "draft_changed", "The draft changed after you opened it. Read it again before you decide. "
                                                 "Nothing was recorded.")
        except ValueError:
            raise ApiError(409, "approvals_unreadable", "The decisions on record for this day cannot be read, so nothing was recorded.")
    return {"ok": True, "record": record}


def confirm(app, name, body):
    """Record a person's word on one problem the agent explained away. The same code as `premarket confirm`."""
    need_day(app, name)
    body = need_object(body)
    by = need_decider(body)
    decision = body.get("decision")
    if decision not in ("confirmed", "refused"):
        raise ApiError(400, "bad_decision", "The decision must be confirmed or refused. Nothing was recorded.")
    note = body.get("note") or ""
    need_note(note)
    item_id, shown = body.get("item_id"), body.get("digest")
    if not isinstance(item_id, str) or (shown is not None and not isinstance(shown, str)):
        raise ApiError(400, "bad_item", "Say which item, by its id. Nothing was recorded.")
    who = saved_person(app, by)       # the desk's file names no role that may confirm: no role rule is made up here
    with app.day_lock(name):
        name_on_record = who["name"] if who else by
        try:
            with prepare_confirmation(
                    app.runs / name, item_id, name_on_record, decision == "refused", note.strip(), shown,
                    story_at=app.story_moment("draft_decision", name),
                    role=who.get("role") if who else None) as change:     # as saved when the person is saved, else as typed
                record = record_change(app, change, name_on_record, "decision",
                                       "%s the agent's explanation of %s." % (decision, item_id), scenario=name)
        except NotExplained:
            raise ApiError(404, "not_explained", "That item is not one of the agent's explanations in the last cite check. "
                                                 "Nothing was recorded.")
        except EntryChanged:
            raise ApiError(409, "explanation_changed", "The agent changed this explanation after you opened it. Read it "
                                                       "again before you decide. Nothing was recorded.")
        except ValueError:
            raise ApiError(409, "confirmations_unreadable", "The confirmations on record for this day cannot be read, so "
                                                            "nothing was recorded.")
    return {"ok": True, "record": record}
