# The hooks

Three Claude Code hooks stand around the agent: the **guard**, the **stop check** and the **quality check**. Claude Code runs them, not the
agent, so they hold when the agent's own rules do not. `.claude/settings.json` wires them. Only a person changes these files: a run nobody
watches cannot write here (the guard refuses it). Standard library only, Python 3.9 or later.

## What is here

| File | Job |
|---|---|
| `guard.py` | Entry of the guard. Reads the call on stdin, asks `hooklib`, exits 0 or 2. |
| `stop.py` | Entry of the stop check. |
| `quality.py` | Entry of the quality check. |
| `hooklib/` | Everything the three are made of. No module keeps state; a function gets what it needs. |

An entry is a few lines. It holds no rule: it reads stdin, calls `hooklib` and exits. If it cannot load `hooklib`, the guard and the stop check
refuse (exit 2) and the quality check says so in one line (exit 0).

| Module of `hooklib/` | Job |
|---|---|
| `payload.py` | The event Claude Code sends, and who is calling (a helper carries an agent id; a run nobody watches sets `PREMARKET_HEADLESS=1`). |
| `paths.py` | A path inside the project: resolved, relative, letter case folded. |
| `activity.py` | The log line (`runs/.activity.jsonl`), with its 20 MB limit. |
| `rules.py` | **The guard's rules as data**: tool names, the exact list of shell commands, commands only a person runs, the places that belong to people, the files the agent may write, the places it may not read. |
| `refusal.py` | How a decision of the guard says no. |
| `guard_tools.py`, `guard_shell.py`, `guard_writes.py`, `guard_reads.py` | The guard's decisions: tools and helpers, shell commands, writes, reads and searches. `pretooluse.py` puts them in order. |
| `stop_session.py`, `stop_findings.py`, `stop_numbercheck.py` | The stop check: what the session wrote, what is unfinished, the number check. `stop_decision.py` decides. |
| `quality_app.py`, `quality_rules.py`, `quality_gates.py`, `quality_state.py`, `quality_base.py` | The quality check: which files are the App's code, the rules that judge one file, the gates, the note it keeps, what they share. `quality_decision.py` decides. |

## Wiring

- **guard**: event `PreToolUse`, matcher `*` (every tool), no timeout set.
- **stop check**: event `Stop`, no matcher, no timeout set.
- **quality check, after an edit**: event `PostToolUse`, matcher `Edit|Write|MultiEdit|NotebookEdit`, `timeout 30` (seconds).
- **quality check, at a stop**: event `Stop`, no matcher, `timeout 120`.
- **quality check, at a helper's stop**: event `SubagentStop`, no matcher, `timeout 120`.

On `Stop` the stop check is listed before the quality check. The quality check runs only when `quality.py` is there (`test ! -f ... ||`).

Exit codes. **Exit 2** blocks a call (guard), holds a run (stop check) or refuses a stop or an edit (quality check), and the sentence on stderr is
shown to the agent. **Exit 0** lets it go on. Exit 1 blocks nothing, so no hook may crash into it.

## The guard (`guard.py`)

Runs before every tool call. Exit 0 means "no objection": the permission rules in `settings.json` still decide. Exit 2 blocks, with one sentence
on stderr that starts `Blocked by the guard hook: `. A call it cannot read, a crash, and code that cannot load all give exit 2.

It refuses, in six rules (the full wording is the header of `hooklib/pretooluse.py`):

1. Shell: anything but an exact list of engine commands (`python3 -m premarket steps|checks|usage|handover|run <day>|cite <day>|recheck ...`) and one test command. `./pm`, and every command only a person runs (`approve`, `confirm`, `set`, `schedule`, `score`, `judge`, `path`, `lab ...`), are refused.
2. Writes inside `runs/`: the agent writes its findings, its pack and its drafts; the engine writes the rest.
3. Writes anywhere else: only the short list in `rules.py` (the borrow check and its test, the skill, the four helpers). Never `inputs/`, `config/`, `evals/`, `memory/`, `feedback/`, the settings or the hooks.
4. Reads of the answer keys, the finished chapters, the unseen day's scores and the desk's past feedback (`NO_READ`).
5. A run nobody watches, and every helper, reads and searches this project only, and names a folder to search.
6. A run nobody watches uses the tools in `RUN_TOOLS` and no other. A helper only reads.

**Log.** Every call it judges leaves one JSON line in `runs/.activity.jsonl`: `ts`, `session`, `session_id`, `tool`, `summary`, `blocked`,
`reason`, `agent`, and when there is one `agent_id`, `agent_type`, `call_id`, `path`, `resolved`, `pattern`, `subagent_type`, `description`. The log stops growing at 20 MB. `PREMARKET_ACTIVITY=off` switches it off. A log that fails never changes a decision.

**Try it.** Exit 2, with its sentence:

    echo '{"tool_name":"Bash","tool_input":{"command":"curl example.com"}}' | python3 .claude/hooks/guard.py

Samples shaped as Claude Code sends them are in `tests/hooks/payloads/` (an allowed read, a refused write by a helper, an engine command, a command only a person runs, a read of the answer keys, a search with no folder).

## The stop check (`stop.py`)

Runs when the agent is about to stop. It looks at the days this session wrote findings, a pack or a draft for (the guard's log says which) and holds the run (exit 2) while a finding has no outcome or no source, or a write is newer than the last number check (`python3 -m premarket cite <day>`). A session that wrote nothing is let go. It holds at most 3 times in a session, then lets the run end and says so in the log. If it cannot run, it holds. With `PREMARKET_ACTIVITY=off` it cannot see what was written, so it holds nothing.

**Log.** One line per stop: `tool` `Stop`, `blocked` true when it held the run, and the reason.

**Try it.** Exit 0 in a project where nothing was written:

    echo '{"session_id":"s","stop_hook_active":false}' | python3 .claude/hooks/stop.py

## The quality check (`quality.py`)

Runs after an edit and when the agent or a helper is about to stop. It checks the App's code (`app/backend`, `app/frontend/src`; the shared library and Practice's screens in `practice-web/src` only get the type check at a stop; `premarket/practice/child.py`, which starts the App, gets the one engine rule that it never imports the App). After an edit it runs the App's rules for that one file (`app/backend/tests/shape/rules`, and `app/frontend/scripts/judge.run.mjs` for the screens) and refuses with `path:line  sentence  (what was found)`. Before a stop it runs the quick gates of `scripts/check_dashboard.py` (`shape` for Python, `types` for TypeScript) and holds at most 3 times. The App's rules need Python 3.11, as `app/backend` does.

It **never locks a session**: whatever it cannot do (a tool is missing, the rules do not load, a timeout), it says in one line and exits 0. It writes nothing in the repo and no line in the activity log; its note (the files this session edited and its count of holds) is one small file in the temporary folder. `QUALITY_MAX_LOAD_PER_CORE` sets how busy the machine may be before the gates are left to the whole run.

**Try it.** Exit 0 and no output for a file that breaks no rule:

    echo '{"hook_event_name":"PostToolUse","tool_name":"Edit","tool_input":{"file_path":"app/backend/desk/main.py"}}' | python3 .claude/hooks/quality.py

## Test them

    python3 -m unittest discover -s tests/hooks -t tests

| Test file | What it holds |
|---|---|
| `test_guard_hook.py`, `test_guard_limits.py`, `test_guard_hook_settings.py` | What the guard decides, call by call, and the settings as a second wall. |
| `test_guard.py` | The six samples, the entry that fails closed, the copies of four lists, the shape of `hooklib`. |
| `test_stop_hook.py`, `test_stop.py` | What the stop check decides and its loop guard; the entry and the log it reads. |
| `test_quality_hook.py`, `test_quality.py` | What the quality check says of an edit and of a stop; the entry, the files it watches and the wiring. |

No test starts Claude or spends anything. The suite is part of `python3 -m unittest discover -s tests`.

## When you change something

- **A rule of the guard**: edit `hooklib/rules.py`. Four lists (`NO_READ`, `NO_READ_FILES`, `AGENT_CODE`, `AGENT_BRIEFS`) are also copied into `guard.py`, because `premarket/review/path.py` reads them out of that file's source and never runs it. Change both; `tests/hooks/test_guard.py` fails when they differ.
- **The engine moves**: the guard names two engine files, `premarket/checks/check_03_borrow.py` (in `AGENT_CODE`) and, in a comment, `premarket/agent/run.py` (the tools it allows must be in `RUN_TOOLS`). They are in `rules.py` and nowhere else in `hooklib/`. Moving one means editing that line and nothing else; `tests/hooks/test_guard.py` fails while a name the rules give is not in the tree.
- **`workshop/start/.claude/hooks/`** holds a copy of `guard.py` and of `stop.py` only. `lab workshop` puts those two back and leaves `hooklib/` as it is, so a change to `hooklib/` is not undone by it.
- A person edits these files, then runs the tests above. The agent cannot: the guard and the settings (`.claude/settings.json`) refuse every write here.
