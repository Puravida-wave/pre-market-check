"""The real commands behind a morning: what a step runs, shown the way a person would type it, and how it is started.

`python3 -m premarket run <day>`, the checks and the cite check are engine commands; the agent and the recheck start Claude Code
(`claude -p`, started by premarket/launch/claude_run.py for the app as well) or the Agent SDK runner. The short commands
(premarket/cli/shortcuts.py), the scheduler (premarket/schedule/schedule.py) and the SDK runner (premarket/launch/agent_sdk.py) all start steps through
here. Commands run as a list of words, never through a shell, and output is flushed as it comes. This is, with the app's own
terminal and server, where processes are started: the guard hook does not let the agent run any of it. `run_gate` starts the eval gate
for `skill accept` (premarket/launch/skill_versions.py).
"""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from premarket.agent import record as agent_record, run as agent_run, stage as agent_stage
from premarket.launch import claude_run, signin
from premarket.agent.stream import CALLED, DELEGATE_TOOLS, FAILED, FINISHED, READ_TOOLS, SAID, WRITE_TOOLS, result_facts, turns_of
from premarket.core.atomic import parse_json
from premarket.core.textutil import PM, clip, complain, how_long, plural, say
from premarket.core.timeutil import AT_ENV

ROOT = Path(__file__).resolve().parents[2]
STEPS = ("run", "agent", "cite", "recheck", "judge")      # what a person or the scheduler may start. Never a decision.
RUNTIMES = ("cli", "sdk")      # how the agent is started: Claude Code on the command line, or Python through the Agent SDK
AGENT_SDK = "premarket.launch.agent_sdk"
GATE = "scripts/ci_evals_gate.py"      # the eval gate: the engine against the answer keys, no model (docs/agents.md, "How they learn")
GATE_MINUTES = 30                      # it runs the engine on every day: it is given this long

NO_CLAUDE = ("Claude Code was not found on this machine, so the agent cannot start. Install Claude Code, then run "
             "`%s ready` to check. Everything else here still works." % PM)


# ---- one real command ---------------------------------------------------------------------------------------
SAFE_WORD = re.compile(r"^[A-Za-z0-9_@%+=:,./-]+$")


def quote(word):
    """How a word is shown, so a person can copy it. Plain words stay plain, the rest go in double quotes."""
    if SAFE_WORD.match(word):
        return word
    if not re.search(r'["$`\\!]', word):
        return '"%s"' % word
    return subprocess.list2cmdline([word]) if os.name == "nt" else shlex.quote(word)


class Command:
    """A real command. By default `python3 -m premarket <words>`. program="claude" is Claude Code.

    env is what the command is started with besides the environment of this process: {"PREMARKET_AT": "13:30"}.
    day and mode ("run" or "recheck") say what the agent works on, when the command starts it: they are what its record and
    its status (premarket/agent/record.py) are written for."""

    def __init__(self, words, program=None, module="premarket", env=None, day=None, mode=None):
        self.words = [str(word) for word in words]
        self.program = program
        self.module = module
        self.env = dict(env or {})
        self.day = day
        self.mode = mode

    def argv(self):
        if self.program is None:
            return [sys.executable or "python3", "-m", self.module] + self.words
        return [self.program] + self.words

    def shown(self):
        head = ("python3 -m " + self.module) if self.program is None else self.program
        assigned = ["%s=%s" % (name, quote(value)) for name, value in sorted(self.env.items())]
        return " ".join(assigned + [head] + [quote(word) for word in self.words])

    def __repr__(self):
        return "Command(%r)" % self.shown()


def engine(*words):
    return Command(words)


def skill_prompt(step, day):
    """What starts the agent: the Chief's skill, for the day, or for its recheck."""
    return "/premarket-run recheck %s" % day if step == "recheck" else "/premarket-run %s" % day


def step_command(step, day, at=None, runtime="cli"):
    """The real command for one step of the morning. The only commands a job or a shortcut can start for a run.

    at is a time of day (HH:MM): every market is then judged at that time. `run` is given --at. The agent and the recheck
    cannot be given a flag for the commands they run, so they start with PREMARKET_AT set instead, and the engine takes it
    as its --at. cite and score judge at the time the run on record was given. runtime says how the agent starts (agent
    and recheck only): "cli" is Claude Code on the command line, "sdk" is premarket/launch/agent_sdk.py."""
    clock = {AT_ENV: at} if at else None
    if step == "run" and at:
        return engine(step, day, "--at", at)
    if step in ("run", "cite", "judge"):
        return engine(step, day)
    if step in ("agent", "recheck") and runtime == "sdk":
        return Command([day] + (["--recheck"] if step == "recheck" else []), module=AGENT_SDK, env=clock)
    if step in ("agent", "recheck"):
        return Command(["-p", skill_prompt(step, day), "--output-format", "stream-json", "--verbose"], program="claude",
                       env=clock, day=day, mode="recheck" if step == "recheck" else "run")
    raise ValueError("%s is not a step. The steps are %s." % (step, ", ".join(STEPS)))


# ---- running a command ---------------------------------------------------------------------------------------

def tool_phrase(block):
    """What the agent did with a tool, in a few plain words."""
    name = block.get("name") if isinstance(block.get("name"), str) else "a tool"
    given = block.get("input") if isinstance(block.get("input"), dict) else {}
    path = next((given[key] for key in ("file_path", "notebook_path", "path", "pattern")
                 if isinstance(given.get(key), str) and given[key]), "")
    if name in DELEGATE_TOOLS:
        return "hands work to %s" % (given.get("subagent_type") or "a specialist")
    if name == "Skill":
        return "uses the skill %s" % (given.get("skill") or "")
    if name in READ_TOOLS:
        return "reads %s" % clip(path or name, 200)
    if name in WRITE_TOOLS:
        return "writes %s" % clip(path or name, 200)
    if isinstance(given.get("command"), str):
        return "runs %s" % clip(given["command"], 200)
    return "uses %s" % name


def assistant_lines(content):
    """Plain lines for the blocks of one assistant message, each a dict as Claude Code prints it: text and tool_use."""
    found = []
    for block in content if isinstance(content, list) else []:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "text" and isinstance(block.get("text"), str) and block["text"].strip():
            found.append(SAID + clip(block["text"], 400))
        elif block.get("type") == "tool_use":
            found.append(CALLED + tool_phrase(block))
    return found


def result_text(failed, seconds=None, cost=None, turns=None):
    """'The agent finished (8 min 24 s, cost $0.43).' Seconds, turns and cost are left out when they are not known."""
    facts = []
    if seconds is not None:
        facts.append(how_long(seconds))
    if turns is not None:
        facts.append(plural(turns, "turn"))
    if cost is not None:
        facts.append("cost $%.2f" % cost)
    more = " (%s)" % ", ".join(facts) if facts else ""
    return "%s%s." % (FAILED if failed else FINISHED, more)


def agent_lines(raw, state):
    """Plain lines for one line of what Claude Code prints. A line this code does not know gives nothing.

    state is a dict: it gets "failed" (True when the agent said it stopped with an error), "seen_result", and "cost_said", the cost the
    last finished line named. Each result message of one run carries the run's total so far (total_cost_usd), so the cost is named again
    only when it changed: a run whose helpers end one by one says its total once, never once per helper."""
    text = raw.strip()
    if not text:
        return []
    if text[0] not in "{[":
        return [clip(text, 300)]        # a plain message from Claude Code itself
    try:
        message = parse_json(text)
    except ValueError:
        return []
    if not isinstance(message, dict):
        return []
    kind = message.get("type")
    if kind == "assistant":
        body = message.get("message")
        content = body.get("content") if isinstance(body, dict) else None
        return assistant_lines([{"type": "text", "text": content}] if isinstance(content, str) else content)
    if kind == "result":
        failed, seconds, cost = result_facts(message)
        state["failed"] = failed
        state["seen_result"] = True
        new_cost = None if cost is not None and cost == state.get("cost_said") else cost
        if cost is not None:
            state["cost_said"] = cost
        return [result_text(failed, seconds, new_cost, turns_of(message))]
    return []


def stream_agent(run):
    """Start Claude Code (premarket/launch/claude_run.py) and print what it does as plain lines. Returns its exit code.

    It does not start (exit code 2) when the guard hook does not answer, nor (exit code 127) when Claude Code is too old for the pinned
    models. A run that outlives the minutes the job card allows
    (agent.json "run") is stopped and ends as a failure (exit code 1). The run's recorder hears every message and writes the record
    and the status."""
    problem = run.guard_refusal()
    if problem:
        complain(problem)
        return 2
    problem = run.version_refusal()
    if problem:
        complain(problem)
        return 127
    state = {"failed": False, "seen_result": False}

    def show(text, message):
        for line in agent_lines(text, state):
            say(line)

    run.start()
    run.read(show, on_error=lambda text: say(clip(text, 300)))
    code = run.finish()
    if run.out_of_time:
        complain(agent_run.OUT_OF_TIME % run.settings)
        return 1
    if code == 0 and not state["failed"]:
        return 0
    return 1 if code == 0 else code


def run_command(command, root=ROOT, which=shutil.which, version_of=None):
    """Run one command in the repo folder and return its exit code. Never through a shell.

    A command that starts Claude Code has a day (step_command gives it one): its run is recorded, and `version_of(program)`
    says which Claude Code it is, and whether it is new enough (the default asks `claude --version`)."""
    run = None
    if command.program is not None:
        try:
            settings = agent_run.read_run_config(root)
        except agent_run.RunConfigError as problem:
            complain(str(problem))
            agent_stage.write_status(root, command.day, agent_stage.NOT_STARTED, agent_record.first_sentence(str(problem)))
            return 2
        found = which(command.program)
        run = claude_run.ClaudeRun(root, [found or command.program] + command.words, command.day, command.mode or "run", settings,
                                   extra_env=command.env, version_of=version_of or signin.claude_version)
        run.begin()
        if not found:
            complain(NO_CLAUDE)
            run.recorder.finish(127, NO_CLAUDE)
            return 127
    sys.stdout.flush()
    try:
        if run is not None:
            return stream_agent(run)
        return subprocess.run(command.argv(), cwd=str(root), env=dict(os.environ, PYTHONUNBUFFERED="1", **command.env)).returncode
    except KeyboardInterrupt:
        say()
        say("Stopped.")
        if run is not None and run.process is not None:
            run.stop(wait=True)
            run.finish()
        elif run is not None:
            run.recorder.finish(130, "stopped by a person")
        return 130
    except OSError as problem:
        reason = "%s could not be started: %s." % (command.program or "Python", problem.strerror or problem)
        complain(reason)
        if run is not None:
            run.recorder.finish(127, reason)
        return 127


def with_run_options(command, root, settings=None):
    """The command, with what keeps a run to this repo and to the job card added when it starts Claude Code: the stage's flags
    (`--setting-sources project`, `--strict-mcp-config`, `--permission-mode dontAsk`, `--allowedTools`: agent_run.stage_flags), and
    the model and the limits (`--model`, `--max-turns`, `--max-budget-usd`: agent_run.options_for_claude). So a run does not depend
    on the person's own Claude Code settings, helpers or model, on a connector the repo did not name, or on a question nobody can
    answer, and it does not go on for ever. settings: the card's run settings when the caller has read them already.
    Raises agent_run.RunConfigError."""
    if command.program != "claude" or "--model" in command.words:
        return command
    return Command(command.words + agent_run.stage_flags() + agent_run.options_for_claude(settings or agent_run.read_run_config(root)),
                   command.program, command.module, command.env, command.day, command.mode)


def switched_off(command, root):
    """The sentence for why a command that starts the agent must not, or None. Only the stage's switch is asked
    (config/flags.json); the status says so on the day, so the board shows the checks' findings as not looked into yet."""
    if command.program != "claude" or command.day is None:
        return None
    return agent_stage.stay_off(root, command.day)


def launch(command, root=ROOT, runner=None):
    """Print the real command, then run it. This is what teaches people the real commands.

    With the agent stage switched off (config/flags.json) it says so, starts nothing and succeeds: the checks' findings are
    there, and a person turned the agent off on purpose."""
    try:
        command = with_run_options(command, root)
    except agent_run.RunConfigError as problem:
        complain(str(problem))
        return 2
    off = switched_off(command, root)
    if off is not None:
        say(off)
        return 0
    say("Running: " + command.shown())
    return (runner or run_command)(command, root)


def run_step(step, day, root=ROOT, runner=None, runtime="cli", at=None):
    """One step of the morning, for the scheduler: print the command, run it, return the exit code.

    at: the time of day (HH:MM) every market is judged at, for a job on a day whose run context pins the clock."""
    return launch(step_command(step, day, at, runtime), root, runner)


def run_gate(root=ROOT):
    """Run the repo's eval gate (python3 scripts/ci_evals_gate.py), show what it says, and give back (passed, what it said). Never through
    a shell. A gate that is not there, will not start or does not finish in GATE_MINUTES has not passed: the reason is said and given back."""
    script = Path(root) / GATE
    if not script.is_file():
        return gate_not_run("The eval gate is not there: %s." % GATE)
    say("Running the eval gate: python3 %s. It runs the engine on every day." % GATE)
    try:
        # No bytecode: the gate imports the repo's own code, and must leave nothing in it.
        done = subprocess.run([sys.executable or "python3", str(script)], cwd=str(root), env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                              timeout=GATE_MINUTES * 60)
    except subprocess.TimeoutExpired:
        return gate_not_run("The eval gate did not finish in %g minutes." % GATE_MINUTES)
    except OSError as problem:
        return gate_not_run("The eval gate could not start (%s)." % (problem.strerror or "no reason given"))
    if done.stdout.strip():
        say(done.stdout.rstrip())
    return done.returncode == 0, done.stdout


def gate_not_run(said):
    """(False, said) for a gate that did not run, after saying so."""
    complain(said)
    return False, said
