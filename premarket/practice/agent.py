"""The agent runner: starts the person's own Claude Code in this folder and turns what it prints into activity.

Claude Code is started by premarket/launch/claude_run.py, the one function that starts `claude -p` for the app, `./pm agent` and the
scheduler alike: in the repo folder, with no shell and no flag that loosens permissions. The repo's own settings and the guard hook
stay in force: it does not start while the agent stage is switched off (config/flags.json) or unless the hook answers
(premarket/launch/headless.py), and the run is marked as one nobody watches (PREMARKET_HEADLESS=1), so the hook also refuses any change to
the code and the briefs the engine would run. A run started here writes the same record as `./pm agent`:
runs/<day>/agent_status.json and a line of runs/agent.log.jsonl. Claude Code prints one JSON object per line. Each line becomes an
event in plain words. A line that is not JSON, or a shape this code does not know, is skipped: the runner never stops because of
what it reads.

Every event of the agents' run carries `run: true` in the feed: what the run said and did, and the hook's lines of its session,
the lead's and its helpers' alike. A person's own Claude Code in the terminal is another session, so its lines never carry it,
whatever helper it uses (is_the_run)."""
from __future__ import annotations

import contextlib
import os
import shutil
import threading
import time

from premarket.agent import record as agent_record, run as agent_run
from premarket.launch import claude_run, commands, headless, signin
from premarket.review import saved
from premarket.agent.stream import DELEGATE_TOOLS, READ_TOOLS, SHELL_TOOLS, WRITE_TOOLS, result_facts
from premarket.launch.lab import hook_wired
from premarket.days.reading import read_json
from premarket.practice.activity import describe_call, scenario_in
from premarket.practice.common import ApiError, clip
from premarket.core.textutil import how_long
from premarket.core.timeutil import now_z

GRACE = 5.0                    # seconds a tool call seen in the stream waits for the hook's own line about it
SILENT_AFTER = 2               # calls that went unmatched, with none ever matched, before the hook is taken to be silent
RECENT_FOR = 20.0              # seconds a hook line waits for the stream's line about the same call
RECENT_KEEP = 80
ACTIVITY_OFF = ("off", "0", "false", "no")


class Held:
    """A tool call that was seen on one side (the stream or the hook log) and is waiting for the other side."""

    def __init__(self, tool, summary, call_id, session, actor="agent", scenario=None, event=None):
        self.tool, self.summary, self.call_id, self.session = tool, summary, call_id, session
        self.actor, self.scenario, self.event = actor, scenario, event
        self.born = time.monotonic()


def sessions_agree(first, second):
    return first is None or second is None or first == second


def pick(candidates, tool, summary, call_id):
    """The call that is the same as this one: by its id, else by tool and text, else the oldest of the same tool."""
    for same in (lambda c: bool(call_id) and c.call_id == call_id, lambda c: c.tool == tool and c.summary == summary,
                 lambda c: c.tool == tool):
        found = next((c for c in candidates if same(c)), None)
        if found is not None:
            return found
    return None


class AgentRunner:
    def __init__(self, app, executable="claude", signed_in=signin.claude_signed_in, guard_check=headless.guard_problem,
                 claude_version=signin.claude_version):
        self.app = app
        self.executable = executable
        self.signed_in = signed_in      # signed_in(program) says whether Claude Code is signed in: True, False or None
        self.guard_check = guard_check  # guard_check(root) is the sentence for why the agent must not start, or None
        self.claude_version = claude_version  # claude_version(program) is (major, minor, patch), or None when it cannot be told
        self._lock = threading.RLock()
        self._run = None                           # the ClaudeRun of the run that works, or worked last
        self._settings = agent_run.DEFAULTS        # the limits of the run that works, or worked last
        self._saw_result = False
        self._clock = time.monotonic()
        self._state = self._idle()
        self._held_lock = threading.Lock()
        self._on_record = (None, frozenset())      # (what runs/agent.log.jsonl looked like, the sessions of the runs it records)
        self._still = None                         # why no run may start just now, while held_still holds
        self._reset_stream()

    def _reset_stream(self):
        self._held = []             # tool calls from the stream that wait for the hook's line
        self._recent = []           # hook lines that came before the stream's line
        self._matched = 0
        self._unmatched = 0
        self._tracking = False
        self._hook_logs = False     # will the guard hook log this run's calls?
        self._silent = False        # it was expected to, and has not
        self._session = None        # the session of the run that works, or worked last, once its stream has said it
        self._delegates = {}        # tool call id of a delegation -> the specialist it went to

    @staticmethod
    def _idle():
        return {"running": False, "scenario": None, "mode": None, "started_at": None, "finished_at": None,
                "exit_code": None, "cost_usd": None, "duration_s": None, "last_text": None}

    # ---- what the app asks ----------------------------------------------------------------------------
    def found(self):
        return shutil.which(self.executable) is not None

    def status(self):
        with self._lock:
            state = dict(self._state)
        return dict(available=self.found(), **state)

    def running(self):
        with self._lock:
            return self._state["running"]

    def version_part(self, scenario):
        """What the agent adds to the version of its day: (running, started, finished). With scenario=None,
        (the day, running, started, finished) of the last run, or None before there was one."""
        with self._lock:
            state = self._state
            if state["scenario"] is None or state["started_at"] is None:
                return None
            if scenario is None:
                return (state["scenario"], state["running"], state["started_at"], state["finished_at"])
            if state["scenario"] != scenario:
                return None
            return (state["running"], state["started_at"], state["finished_at"])

    def busy_with(self, scenario):
        with self._lock:
            return self._state["running"] and self._state["scenario"] == scenario

    def at_work_on(self, scenario):
        """The mode ("run" or "recheck") of the run at work on this day, or None."""
        with self._lock:
            return self._state["mode"] if self._state["running"] and self._state["scenario"] == scenario else None

    def require_sign_in(self):
        """Refuse at once when Claude Code is signed out and no key or cloud account is set to run without it: the run
        would stop the same way a moment later. The answer is the one `ready` gives. Nothing is refused on a guess."""
        program = shutil.which(self.executable)
        if program is None:
            return      # start() says so, in its own words
        signed_out = signin.refusal(program, self.signed_in)
        if signed_out:
            raise ApiError(503, "claude_not_signed_in", signed_out)

    def new_run(self, scenario, mode):
        """The ClaudeRun for a start, with the same command `./pm agent` shows and runs (premarket/launch/commands.py).
        Returns (the run, whether Claude Code was found). Raises ApiError when the job card's settings cannot be used."""
        program = shutil.which(self.executable)
        try:
            settings = agent_run.read_run_config(self.app.root)
        except agent_run.RunConfigError as problem:
            raise ApiError(409, "agent_config_unusable", str(problem))
        command = commands.with_run_options(commands.step_command("recheck" if mode == "recheck" else "agent", scenario),
                                            self.app.root, settings)
        run = claude_run.ClaudeRun(self.app.root, [program or self.executable] + command.words, scenario, command.mode, settings,
                                   extra_env=command.env, runs=self.app.runs, version_of=self.claude_version)
        return run, program is not None

    def require_may_start(self, run):
        """Refuse at once when the agent stage is switched off (config/flags.json), the guard hook would not hold (an agent nobody
        watches must not run without its wall), or Claude Code is too old for the pinned models. Each is said in the day's status,
        as it is for `./pm agent`."""
        off = run.switch_refusal()
        if off is not None:
            raise ApiError(409, "agent_switched_off", agent_record.first_sentence(off))
        problem = run.guard_refusal(self.guard_check)
        if problem:
            raise ApiError(503, "guard_not_working", problem)
        problem = run.version_refusal()
        if problem:
            raise ApiError(503, "claude_too_old", problem)

    def start(self, scenario, mode):
        run = found = None
        if not self.running():      # asked outside the lock: a slow answer must not hold up the page's own questions
            self.require_sign_in()
            run, found = self.new_run(scenario, mode)
            self.require_may_start(run)
        with self._lock:
            if self._still is not None:
                raise ApiError(409, "not_now", self._still)
            if self._state["running"] or run is None:
                raise ApiError(409, "agent_running", "The agent is already running. Wait for it to finish.")
            run.begin()
            if not found:
                run.recorder.finish(127, commands.NO_CLAUDE)
                raise ApiError(503, "claude_not_found", "Claude Code was not found on this machine.")
            try:
                run.start()
            except OSError:
                run.recorder.finish(127, "Claude Code was found but could not be started.")
                raise ApiError(503, "claude_not_started", "Claude Code was found but could not be started.")
            self._run = run
            self._settings = run.settings
            self._saw_result = False
            with self._held_lock:
                self._reset_stream()
                self._tracking = True
                self._hook_logs = self._hook_will_log()
            self._state = dict(self._idle(), running=True, scenario=scenario, mode=mode, started_at=now_z())
            self._clock = time.monotonic()
            snapshot = self.status()
        self._add("agent", "start", "started the recheck of %s" % scenario if mode == "recheck" else "started a run of %s" % scenario,
                  scenario=scenario)
        self.app.bus.publish("agent", snapshot)
        threading.Thread(target=self._watch, args=(run, scenario), name="premarket-agent", daemon=True).start()
        return snapshot

    @contextlib.contextmanager
    def held_still(self, why):
        """Hold the runner still for work that removes the runs: until it is over no run starts here, and a start is refused
        with `why`. Refused itself when a run works, whichever day it works on."""
        with self._lock:
            if self._state["running"]:
                raise ApiError(409, "agent_busy", "The agents are working on %s. Wait for them to finish. Nothing was reset."
                               % self._state["scenario"])
            self._still = why
            try:
                yield
            finally:
                self._still = None

    def forget(self):
        """Go back to the state before any run: the last run's status, its session and the calls still waiting for their other
        half. A run that is working is left alone. Returns whether it forgot."""
        with self._lock:
            if self._state["running"]:
                return False
            self._run = None
            self._saw_result = False
            self._state = self._idle()
            with self._held_lock:
                self._reset_stream()
            snapshot = self.status()
        self.app.bus.publish("agent", snapshot)
        return True

    def shutdown(self):
        """The app is closing: do not leave Claude Code running behind it."""
        with self._lock:
            run = self._run if self._state["running"] else None
        if run is not None:
            run.stop(wait=True)

    # ---- which lines are the run's -------------------------------------------------------------------
    def _add(self, actor, kind, text, detail=None, **more):
        """One event of the run in the feed: what the run itself said or did."""
        return self.app.store.add("agent", actor, kind, text, detail, run=True, **more)

    def _sessions_on_record(self):
        """The sessions of the runs in runs/agent.log.jsonl, read again only when the file has changed."""
        try:
            info = os.stat(os.path.join(str(self.app.runs), "agent.log.jsonl"))
            seen = (info.st_mtime_ns, info.st_size)
        except OSError:
            seen = None
        if seen != self._on_record[0]:
            records = agent_record.read_records(self.app.root, runs=self.app.runs) if seen is not None else []
            self._on_record = (seen, frozenset(record["session_id"] for record in records
                                               if isinstance(record.get("session_id"), str) and record["session_id"]))
        return self._on_record[1]

    def _saved_sessions(self):
        """The sessions of the saved runs that ship: their calls are in the hook's log once a saved run is loaded."""
        try:
            days = [path.name for path in self.app.root.joinpath(*saved.SAVED_FOLDER).iterdir() if path.is_dir()]
        except OSError:
            return set()
        return {saved.saved_session(self.app.root, day) for day in days} - {None}

    def is_the_run(self, session, held=None):
        """True when a line of the hook's log is the agents' run and not a person's own Claude Code: its session is the one of the
        run that works now, of a run on record (runs/agent.log.jsonl), or of a saved run. `held` is the stream's copy of the same
        call, when this runner had one: the run made that call, also before its stream has said which session it is."""
        if not isinstance(session, str) or not session:
            return held is not None
        with self._held_lock:
            mine = self._session
        if session == mine or (mine is None and held is not None):
            return True
        return session in self._sessions_on_record() or session in self._saved_sessions()

    # ---- one record of each tool call -----------------------------------------------------------------
    def _hook_will_log(self):
        """Will the guard hook write this run's tool calls to runs/.activity.jsonl? If not, the stream is the only record."""
        if os.environ.get("PREMARKET_ACTIVITY", "").strip().lower() in ACTIVITY_OFF:
            return False
        settings = read_json(self.app.root / ".claude" / "settings.json")
        return ((self.app.root / ".claude" / "hooks" / "guard.py").is_file() and isinstance(settings, dict)
                and hook_wired(settings, "Bash"))

    def claim(self, record):
        """The hook logged a call. Returns the stream's copy of it when this runner holds one (it is dropped: the
        hook line is the record), else None. A hook line that came first is remembered for the stream's line."""
        tool = record.get("tool") if isinstance(record.get("tool"), str) else ""
        summary = record.get("summary") if isinstance(record.get("summary"), str) else ""
        call_id = record.get("call_id") if isinstance(record.get("call_id"), str) else None
        session = record.get("session") if isinstance(record.get("session"), str) else None
        with self._held_lock:
            found = pick([h for h in self._held if sessions_agree(h.session, session)], tool, summary, call_id)
            if found is not None:
                self._held.remove(found)
                self._matched += 1
                return found
            if self._tracking:
                self._recent = [h for h in self._recent if time.monotonic() - h.born < RECENT_FOR][-RECENT_KEEP:]
                self._recent.append(Held(tool, summary, call_id, session))
        return None

    def _was_logged_first(self, tool, summary, call_id):
        """The hook line for this stream call is already in the feed."""
        with self._held_lock:
            self._recent = [h for h in self._recent if time.monotonic() - h.born < RECENT_FOR]
            found = pick([h for h in self._recent if sessions_agree(h.session, self._session)], tool, summary, call_id)
            if found is not None:
                self._recent.remove(found)
                self._matched += 1
            return found is not None

    def release(self, everything=False):
        """Give the feed the stream's copy of every call the hook has not logged in time (or, at the end of the
        run, of every call still held). So when the hook does not log, the feed is still complete."""
        now = time.monotonic()
        with self._held_lock:
            due = [h for h in self._held if everything or now - h.born >= GRACE]
            if not due:
                return
            self._held = [h for h in self._held if h not in due]
            if not everything:
                self._unmatched += len(due)
                if self._matched == 0 and self._unmatched >= SILENT_AFTER:
                    self._silent = True   # nothing the hook should have logged ever was: stop waiting for it
        for held in due:
            kind, sentence, detail = held.event
            self._add(held.actor, kind, sentence, detail, scenario=held.scenario, call_id=held.call_id)

    def _sync_hook(self):
        """Read the hook's log now, so what the hook logged before this moment is in the feed before what comes next."""
        try:
            self.app.watcher.look_at_log()
        except Exception:   # noqa: BLE001 - the log is a view: it never stops the run
            pass

    # ---- reading what it prints -----------------------------------------------------------------------
    def _watch(self, run, scenario):
        """Read what the run prints until it ends, then finish it: the record and the status are written, and the app says so."""
        try:
            run.read(self._handle_line)
        finally:
            self._finish(run, scenario, run.finish())

    def _handle_line(self, text, message):
        if message is None:
            return
        kind = message.get("type")
        if isinstance(message.get("session_id"), str):
            self._session = message["session_id"]
        if kind == "assistant":
            self._handle_assistant(message)
        elif kind == "result":
            self._handle_result(message)

    def _handle_assistant(self, message):
        parent = message.get("parent_tool_use_id")
        actor = (self._delegates.get(parent) if isinstance(parent, str) else None) or "agent"   # a specialist, when it speaks
        body = message.get("message")
        content = body.get("content") if isinstance(body, dict) else None
        if isinstance(content, str):
            content = [{"type": "text", "text": content}]
        if not isinstance(content, list):
            return
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text" and isinstance(block.get("text"), str):
                self._say(block["text"], actor)
            elif block.get("type") == "tool_use" and isinstance(block.get("name"), str):
                self._tool(block, actor)

    def _say(self, text, actor="agent"):
        text = clip(text, 400)
        if not text:
            return
        self._sync_hook()
        with self._lock:
            scenario = self._state["scenario"]
            self._state["last_text"] = clip(self.app.scrub(text), 300)
            snapshot = self.status()
        self._add(actor, "say", text, scenario=scenario)
        self.app.bus.publish("agent", snapshot)

    def _tool(self, block, actor="agent"):
        name = block["name"]
        given = block.get("input") if isinstance(block.get("input"), dict) else {}
        text = lambda *keys: next((given[key] for key in keys if isinstance(given.get(key), str) and given[key]), None)
        scrub = self.app.scrub
        shell = name in SHELL_TOOLS or ("command" in given and name not in READ_TOOLS + WRITE_TOOLS)
        if name in DELEGATE_TOOLS:
            summary = "handed work to %s" % (text("subagent_type") or "a specialist")
        elif shell:
            summary = scrub(clip(given.get("command") or "", 300))
        elif name == "Skill":
            summary = clip("skill %s %s" % (given.get("skill") or "", given.get("args") or ""))
        else:
            summary = scrub(text("file_path", "notebook_path", "path", "pattern") or name)
        path = text("file_path", "notebook_path", "path")
        kind, sentence, detail = describe_call(
            name, summary, scrub(path) if path else None, scrub(text("pattern")) if text("pattern") else None,
            text("subagent_type"), text("description"))
        with self._lock:
            scenario = self._state["scenario"]
        about = scenario_in(" ".join(part for part in (summary, path or "", text("description") or "") if part),
                            self.app.known_days()) or scenario
        call_id = block.get("id") if isinstance(block.get("id"), str) else None
        if name in DELEGATE_TOOLS and call_id and text("subagent_type"):
            self._delegates[call_id] = text("subagent_type")
        if self._hook_logs and not self._silent:
            # The hook logs this call too, with the decision. Wait for its line: it is the record of the call.
            if not self._was_logged_first(name, summary, call_id):
                with self._held_lock:
                    self._held.append(Held(name, summary, call_id, self._session, actor, about, (kind, sentence, detail)))
            return
        self._add(actor, kind, sentence, detail, scenario=about, call_id=call_id)

    def _handle_result(self, message):
        failed, seconds, cost = result_facts(message)
        seconds = None if seconds is None else round(seconds, 1)
        cost = None if cost is None else round(float(cost), 4)
        parts = []
        if seconds is not None:
            parts.append(how_long(seconds))
        if cost is not None:
            parts.append("cost $%.2f" % cost)
        facts = " (%s)" % ", ".join(parts) if parts else ""
        outcome = message.get("result") if isinstance(message.get("result"), str) else None
        outcome = agent_run.reason_for(message.get("subtype"), self._settings) or outcome    # a limit says which one
        with self._lock:
            self._saw_result = True
            self._state["cost_usd"] = cost
            self._state["duration_s"] = seconds
            scenario = self._state["scenario"]
        text = ("stopped with an error%s." if failed else "finished%s.") % facts
        self._sync_hook()
        self.release(everything=True)   # what the hook did not log still belongs in the feed, before the end of it
        self._add("agent", "finish", text, detail=outcome, scenario=scenario, cost_usd=cost, duration_s=seconds)

    def _finish(self, run, scenario, code):
        with self._lock:
            if self._run is not run:
                return
            saw, late = self._saw_result, run.out_of_time
            tail = run.stderr[-1] if run.stderr else None
            self._tracking = False
            self._state.update(running=False, finished_at=now_z(), exit_code=code)
            if self._state["duration_s"] is None:
                self._state["duration_s"] = round(max(0.0, time.monotonic() - self._clock), 1)
            snapshot = self.status()
        self._sync_hook()
        self.release(everything=True)
        if not saw:   # Claude Code did not say how it ended, so the exit code does
            if late:
                self._add("agent", "finish", "stopped with an error: it ran out of time.", detail=agent_run.OUT_OF_TIME % self._settings,
                          scenario=scenario)
            elif run.stopping:     # the app was closed while it worked
                self._add("agent", "finish", "was stopped when the app closed.", scenario=scenario)
            elif code == 0:
                self._add("agent", "finish", "finished.", scenario=scenario)
            else:
                self._add("agent", "finish", "stopped with an error (exit code %s)." % code, detail=tail, scenario=scenario)
        self.app.bus.publish("agent", snapshot)
