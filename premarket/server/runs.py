"""The runs: what a day's run looks like, and the commands that make it.

Reading builds one answer from the files in runs/<day>/. The commands start the real command line in a fresh
process (child.py), one at a time per day. Nothing here decides a state, a citation or a score."""
from __future__ import annotations

import hashlib
import re

from premarket import board, people, saved, story, validation
from premarket.adoption import decision_standing, latest_by_draft
from premarket.approve import PLACEHOLDER_NAMES, DraftChanged, record_decision
from premarket.canvas import build_data
from premarket.gate import (EntryChanged, NotExplained, approval_problems, explained, out_of_date_detail, out_of_date_note,
                            out_of_date_record, read_for_decision, record_confirmation)
from premarket.reading import check_rows, market_rows, read_evidence, read_json, read_text, score_lines
from premarket.server import child
from premarket.server.common import ApiError, PHASES, need_object
from premarket.server.days import need_day, refuse_while_agent_works
from premarket.server.desk import need_may
from premarket.states import KNOWN_EXPLANATION, MUST_EXPLAIN_STATES
from premarket.timeutil import clock_text

FLAGGED = MUST_EXPLAIN_STATES + (KNOWN_EXPLANATION,)


# ---- reading -----------------------------------------------------------------------------------------------
def gate_of(app, name, draft_name):
    """Why a draft cannot be approved now: [] when it can (premarket/gate.py)."""
    return approval_problems(app.runs / name, app.inputs / name, app.root / "config", draft_name, name)


def read_drafts(folder):
    """The drafts of a run with the latest decision on each, and how that decision stands against the text now."""
    drafts_dir = folder / "drafts"
    if not drafts_dir.is_dir():
        return []
    latest = latest_by_draft(read_json(folder / "approvals.json"))
    found = []
    for path in sorted(drafts_dir.glob("*.md")):
        if not path.is_file() or path.is_symlink():
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        record = latest.get(path.stem)
        decision = None
        if record:
            decision = {"decision": record.get("decision"), "by": str(record.get("by") or ""),
                        "at": str(record.get("at") or ""), "note": str(record.get("note") or ""),
                        "standing": decision_standing(drafts_dir, record.get("draft"), record.get("sha256"))}
            if record.get("story_at"):
                decision["story_at"] = str(record["story_at"])   # the time of the story; `at` keeps the real UTC time
            if isinstance(record.get("role"), str) and record["role"]:
                decision["role"] = record["role"]                # the role the person had saved when they decided
            if isinstance(record.get("out_of_date"), dict):
                decision["out_of_date"] = record["out_of_date"]  # decided while the number check said other findings were out of date
        marks = read_json(drafts_dir / ("%s.marks.json" % path.stem))     # the judge's marks, when a person asked for them: advisory
        found.append({"name": path.name, "owner": path.stem, "text": data.decode("utf-8", "replace"),
                      "sha256": hashlib.sha256(data).hexdigest(), "decision": decision, "marks": marks if isinstance(marks, dict) else None})
    return found


def read_history(folder):
    """The earlier runs of a day, newest first. `at` is the time of day the run judged every market at, when its record says."""
    found = []
    base = folder / "history"
    if base.is_dir():
        for path in base.iterdir():
            record = read_json(path / "run.json")
            if isinstance(record, dict):
                found.append({"run_id": str(record.get("run_id") or path.name),
                              "started_at": str(record.get("started_at") or ""), "phase": str(record.get("phase") or ""),
                              "at": record.get("clock_utc") or record.get("at")})
    found.sort(key=lambda entry: (entry["started_at"], entry["run_id"]), reverse=True)
    return found[:50]


def out_of_date_summary(citation):
    """The sentence for a number check that found the findings out of date: 'The findings are out of date: they were written under other
    settings (...), so 2 items no longer match the checks. Run the agent again.'"""
    sentence = str((citation.get("out_of_date") or {}).get("sentence") or "").strip()
    if sentence.startswith("The findings were written"):
        return "The findings are out of date: they were written" + sentence[len("The findings were written"):]
    return "The findings are out of date: " + (sentence or "they were written under other settings. Run the agent again.")


def open_items(evidence):
    return [item for check in evidence["checks"] for item in check["items"] if item.get("state") in MUST_EXPLAIN_STATES]


def changes_counts(text):
    """'2 resolved, 1 new, 0 changed state' from the headings of changes.md, or None."""
    found = dict((key, int(number)) for key, number in re.findall(
        r"^## (Resolved|New|Changed state)[^\n]*?: (\d+)\s*$", text or "", re.MULTILINE))
    if len(found) < 3:
        return None
    return "%d resolved, %d new, %d changed state." % (found["Resolved"], found["New"], found["Changed state"])


def step_rows(app, name, run, evidence, findings_there, citation, drafts, pack, changes, validated=None):
    """The 13 steps with a status, a sentence and, when there is something to check, a validation each, from the files only.

    `validated` is what the validations read besides the run and the evidence (premarket/validation.py)."""
    flow = app.workflow()["steps"]
    recorded = {step.get("n"): step for step in (run or {}).get("steps") or [] if isinstance(step, dict)}
    rows = []
    for step in flow:
        n = step["n"]
        status, summary = "idle", ""
        if n <= 6:
            if evidence is not None or n in recorded:
                status = "done"
            summary = str((recorded.get(n) or {}).get("summary") or "")
        elif n <= 9:
            if findings_there:
                status = "done"
        if n == 7:
            summary = "The agent wrote findings.json." if findings_there else (
                "The evidence sheet is ready. Start the agent to look into it." if evidence is not None else
                "Run the checks first.")
        elif n == 8 and findings_there and evidence is not None:
            streams = {check["stream"] for check in evidence["checks"]
                       if any(item.get("state") in MUST_EXPLAIN_STATES for item in check["items"])}
            summary = "%d open items went to %d investigators." % (len(open_items(evidence)), len(streams))
        elif n == 9 and findings_there:
            doc = read_json(app.runs / name / "findings.json")
            count = len(doc.get("findings") or []) if isinstance(doc, dict) and isinstance(doc.get("findings"), list) else 0
            threads = len((evidence or {}).get("threads") or [])
            summary = "%d findings, from %d candidate threads." % (count, threads)
        elif n == 10 and citation is not None:
            counts = citation.get("counts") or {}
            if citation.get("ok"):
                status = "done"
                summary = "%s of %s citations hold." % (counts.get("citations_resolved", 0), counts.get("citations_checked", 0))
            elif citation.get("status") == "out_of_date" and not citation.get("failures"):
                status = "out_of_date"          # not a failure: the rows and numbers hold, and a setting moved after the agents wrote
                summary = out_of_date_summary(citation)
            else:
                status = "failed"
                summary = "The citation check failed with %d problems. Fix the findings and check again." % len(
                    citation.get("failures") or [])
        elif n == 11:
            if drafts:
                status = "done"
                summary = "%d draft%s, one per owner. Send is disabled." % (len(drafts), "" if len(drafts) == 1 else "s")
            elif pack:
                summary = "No drafts. Nothing needed escalating."
        elif n == 12 and drafts:
            decided = sum(1 for d in drafts if d["decision"] and d["decision"]["standing"] == "current")
            status = "done" if decided == len(drafts) else "waiting"
            summary = "%d of %d drafts decided by a person. 0 sent." % (decided, len(drafts))
        elif n == 13 and changes is not None:
            status = "done"
            summary = changes_counts(changes) or "changes.md is written."
        row = {"n": n, "key": step["key"], "name": step["name"], "who": step["who"], "status": status, "summary": summary}
        checked = validation.validate(n, run=run, evidence=evidence, citation=citation, changes=changes,
                                      drafts_list=drafts, **(validated or {}))
        if checked is not None:
            row["validation"] = checked
        rows.append(row)
    agent = app.agent.status()
    if agent["running"] and agent["scenario"] == name:
        if agent["mode"] == "recheck":
            target = rows[12]
        else:
            target = next((row for row in rows if row["status"] != "done"), None)
        if target is not None:
            target["status"] = "active"
    return rows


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
        findings = read_json(folder / "findings.json")
        citation = read_json(folder / "citation_check.json")
        citation = citation if isinstance(citation, dict) else None
        pack = read_text(folder / "readiness_pack.md")
        changes = read_text(folder / "changes.md")
        card = read_text(folder / "scorecard.md")
        judge = read_json(folder / "judge.json")
        path = read_json(folder / "path.json")
        drafts = read_drafts(folder)
        for draft in drafts:
            draft["blocked"] = [app.scrub(text) for text in gate_of(app, name, draft["name"])]
            note = out_of_date_note(app.runs / name, app.inputs / name, app.root / "config", draft["name"])
            draft["out_of_date_note"] = app.scrub(note) if note else None    # beside a draft that can be decided while others are out of date
            draft["out_of_date_detail"] = [app.scrub(text) for text in out_of_date_detail(app.runs / name, app.root / "config", draft["name"])]
        downgrades = explained(folder)
        try:
            canvas = build_data(name, str(app.inputs), str(app.runs))
        except Exception:   # noqa: BLE001 - the canvas is a view: a run it cannot draw is still a run
            canvas = None
        steps = step_rows(app, name, run, evidence, (folder / "findings.json").is_file(),
                          citation if (folder / "citation_check.json").is_file() else None, drafts, pack, changes,
                          validated={"dictionary": read_json(app.root / "config" / "dictionary.json"),
                                     "headers": validation.input_headers(app.inputs / name), "card": read_json(app.root / "agent.json"),
                                     "findings_doc": findings if isinstance(findings, dict) else None,
                                     "routing": read_json(app.root / "config" / "routing.json"),
                                     "approvals": read_json(folder / "approvals.json")})
    state = {"scenario": name, "version": version, "run": run, "steps": steps, "canvas": canvas,
             "markets": [], "checks": [], "totals": None, "threads": [], "findings": findings,
             "citation_check": citation, "drafts": drafts, "explained": downgrades, "changes": changes,
             "scorecard": {"text": card, "lines": score_lines(card)} if card is not None else None,
             "judge": judge if isinstance(judge, dict) else None,
             "path": path if isinstance(path, dict) else None, "history": read_history(folder),
             "agent": board.agent_status(folder)}      # whether the agents ran, in the block the board sends: state, reason, at, saved
    if evidence is not None:
        state["markets"] = market_rows(evidence)
        state["checks"] = check_rows(evidence)
        totals = evidence.get("totals") or {}
        flagged = sum(1 for check in evidence["checks"] for item in check["items"] if item.get("state") in FLAGGED)
        state["totals"] = {"items": totals.get("items"), "item_states": totals.get("item_states") or {},
                           "flags": flagged, "checks": totals.get("checks"),
                           "needs_attention": totals.get("needs_attention"),
                           "needs_agent_review": totals.get("needs_agent_review"),
                           "files": sum(1 for p in (app.inputs / name).glob("*.csv") if p.is_file())}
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
    with app.day_lock(name):
        code, out, err = child.cli(app, "run", name, "--until", until, "--phase", phase, *at)
        if code != 0:
            raise ApiError(409, "run_failed", "The run could not finish: %s" % child.complaint(app, out, err))
        run_id, lines = lines_of_run(app, name)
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


def run_score(app, name, body):
    need_day(app, name)
    body = optional_body(body)
    refuse_while_agent_works(app, name)
    with app.day_lock(name):
        phase = phase_for(app, name, body)
        code, out, err = child.cli(app, "score", name, "--phase", phase)
        if code != 0:
            raise ApiError(409, "score_failed", "The score could not be made: %s" % child.complaint(app, out, err))
    app.store.add("engine", "engine", "command", "scored %s against the answer keys" % name, scenario=name)
    return {"ok": True, "report": app.scrub(out.rstrip("\n")), "lines": score_lines(out)}


def run_path(app, name, body):
    """Check from the agent's action log whether it took the right path (premarket/path.py). Code only: no model, no network.

    Exit 0 means every line passed, 1 that a line failed; both leave path.json. 2 means no session worked on the day."""
    need_day(app, name)
    optional_body(body)
    refuse_while_agent_works(app, name)   # the log of a session still going is not finished
    with app.day_lock(name):
        code, out, err = child.cli(app, "path", name)
        if code not in (0, 1):
            raise ApiError(409, "path_failed", "The path could not be checked: %s" % child.complaint(app, out, err))
        result = read_json(app.runs / name / "path.json")
    result = result if isinstance(result, dict) else None
    failed = [check["label"] for check in (result or {}).get("checks") or [] if check.get("passed") is False]
    app.store.add("engine", "engine", "command", "checked the agent's path for %s: %s" % (
        name, "every line passed" if code == 0 else "%d line%s failed" % (len(failed), "" if len(failed) == 1 else "s")), scenario=name)
    return {"ok": True, "passed": code == 0, "report": app.scrub(out.rstrip("\n")), "result": result}


def run_judge(app, name, body):
    """Grade the drafts of a day with the AI judge (premarket/judge.py). It is advisory: it decides nothing.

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
    """Load the saved run for a day whose live agent run failed or hit a rate limit (premarket/saved.py), then run the cite check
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
    app.store.add("engine", "engine", "command", "loaded the saved run for %s: %d files" % (name, len(loaded["loaded"])), scenario=name)
    return {"ok": True, "loaded": loaded["loaded"], "cite_passed": cite_code == 0, "path_passed": path_code == 0}


def need_decider(body):
    """The name a decision is recorded under: the person's own, in one line, and not a placeholder like NAME or Your name."""
    by = body.get("by")
    if not isinstance(by, str) or not by.strip():
        raise ApiError(400, "name_needed", "Type your name to record a decision. Nothing was recorded.")
    by = by.strip()
    if len(by) > 80 or any(ord(char) < 32 for char in by):
        raise ApiError(400, "bad_name_text", "The name is too long or has a character that cannot be saved. Nothing was recorded.")
    if by.lower() in PLACEHOLDER_NAMES:
        raise ApiError(400, "name_needed", "Put your own name, not %s. Nothing was recorded." % by)
    return by


def decide(app, name, body):
    """Record a person's decision on a draft. The same code as `premarket approve`. Nothing is sent."""
    need_day(app, name)
    body = need_object(body)
    by = need_decider(body)
    decision = body.get("decision")
    if decision not in ("approved", "rejected"):
        raise ApiError(400, "bad_decision", "The decision must be approved or rejected. Nothing was recorded.")
    need_may(app, by, people.APPROVE_DRAFTS, name)   # only a role that may approve drafts, and a refusal goes on the record
    who = people.person_named(app.root / "config", by)   # saved: need_may has said so. The record keeps the name and the role as saved
    note = body.get("note", "")
    if note is None:
        note = ""
    if not isinstance(note, str) or len(note) > 500 or any(ord(char) < 32 and char not in "\t\n" for char in note):
        raise ApiError(400, "bad_note", "The note must be text of up to 500 characters. Nothing was recorded.")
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
        problems = approval_problems(folder, app.inputs / name, app.root / "config", draft.name, name, read) if approving else []
        if problems:
            raise ApiError(409, "approval_blocked", app.scrub("Not approved yet. %s You can still reject it. "
                                                              "Nothing was recorded." % " ".join(problems)))
        try:     # an approval is of the bytes read above, which are the ones the check read and the person was shown
            record, _ = record_decision(folder, draft, who["name"], not approving, note.strip(), digest if approving else shown,
                                        story_at=story.moment(app.root / "config", "draft_decision"), role=who.get("role"),
                                        out_of_date=out_of_date_record(read[0]) if approving else None)
        except DraftChanged:
            raise ApiError(409, "draft_changed", "The draft changed after you opened it. Read it again before you decide. "
                                                 "Nothing was recorded.")
        except ValueError:
            raise ApiError(409, "approvals_unreadable", "The decisions on record for this day cannot be read, so nothing was recorded.")
    app.store.add("person", record["by"], "decision", "%s %s. Nothing was sent." % (record["decision"], draft.name),
                  scenario=name)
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
    if not isinstance(note, str) or len(note) > 500 or any(ord(char) < 32 and char not in "\t\n" for char in note):
        raise ApiError(400, "bad_note", "The note must be text of up to 500 characters. Nothing was recorded.")
    item_id, shown = body.get("item_id"), body.get("digest")
    if not isinstance(item_id, str) or (shown is not None and not isinstance(shown, str)):
        raise ApiError(400, "bad_item", "Say which item, by its id. Nothing was recorded.")
    who = people.person_named(app.root / "config", by)       # the desk's file names no role that may confirm: no role rule is made up here
    with app.day_lock(name):
        try:
            record, _ = record_confirmation(app.runs / name, item_id, who["name"] if who else by, decision == "refused", note.strip(), shown,
                                            story_at=story.moment(app.root / "config", "draft_decision"),
                                            role=who.get("role") if who else None)     # as saved when the person is saved, else as typed
        except NotExplained:
            raise ApiError(404, "not_explained", "That item is not one of the agent's explanations in the last cite check. "
                                                 "Nothing was recorded.")
        except EntryChanged:
            raise ApiError(409, "explanation_changed", "The agent changed this explanation after you opened it. Read it "
                                                       "again before you decide. Nothing was recorded.")
        except ValueError:
            raise ApiError(409, "confirmations_unreadable", "The confirmations on record for this day cannot be read, so "
                                                            "nothing was recorded.")
    app.store.add("person", record["by"], "decision", "%s the agent's explanation of %s." % (record["decision"], item_id),
                  scenario=name)
    return {"ok": True, "record": record}
