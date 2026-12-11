"""The agents: the lead and the four helpers, each with what its brief says it does, the model it runs on and the tools it may use, the
checks the engine sends to each helper's stream, how the judge marks (its settings and its rubric) and the hooks the settings wire around
them all. The briefs are read as the workshop's own code reads them (premarket/launch/lab.py)."""
from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from premarket.agent import run as agent_run
from premarket.checks import CHECKS
from premarket.judge import judge as judge_module
from premarket.launch import lab as lab_module
from premarket.skills.skills import skill_names

from desk.sources.files import read_head, read_object, read_whole
from desk.sources.shape import DataApp
from desk.sources.unreadable import UnreadableError, unreadable_on_disk_error

BRIEF_BYTES = 16 * 1024                        # how much of a brief is read: its front matter is at the top
SKILLS_BYTES = 1024 * 1024                     # the biggest brief that is read whole, for the skills it names
LEAD = "premarket-run"                         # the skill that is the lead
JUDGE = "judge"
JUDGE_DOES = "marks drafts in the evals only"
NO_TOOLS = "none"
ANY_TOOL = "every tool (the brief has no tools line)"
USE_WHEN = re.compile(r"(?<=\.)\s+Use\s")
NAMED = re.compile(r"`([a-z][a-z0-9-]*)`")      # a name in backticks, as a brief writes a skill
HOOK_FILE = re.compile(r"\.claude/hooks/([\w.-]+)")   # the hook a command runs: the first file it names under .claude/hooks/
NOT_HOOKS = ".claude/settings.json holds hooks in a shape this page cannot read: {}."


def does_of(description: str) -> str:
    """What a brief says its agent does: its description up to the sentence that says when to use it."""
    return USE_WHEN.split(" ".join(description.split()), maxsplit=1)[0]


def skills_named(text: str, folders: Sequence[str]) -> list[str]:
    """The skills a brief names: the words in backticks that are folders of .claude/skills/, in the order the brief first names them, each
    once. A word in backticks that is no skill (a helper, a file, a command) is not one."""
    return [name for name in dict.fromkeys(NAMED.findall(text)) if name in folders]


def tools_of(meta: dict[str, Any]) -> str:
    """The `tools:` line of a brief as one line; a brief that bars every tool says none, and a brief with no line says so."""
    tools = meta.get("tools")
    if isinstance(tools, list):
        return ", ".join(tools)
    if isinstance(tools, str) and tools:
        return tools
    return NO_TOOLS if meta.get("disallowedTools") else ANY_TOOL


def hook_of(event: str, matcher: str | None, wired: object) -> dict[str, Any]:
    """One hook of an entry of the settings: its event, the matcher of its entry, the file its command runs (None when the command names
    none of .claude/hooks/) and its timeout in seconds (None when it has none that is a number). A hook that is not an object is not one."""
    if not isinstance(wired, dict):
        raise UnreadableError(NOT_HOOKS.format(f"a hook of {event} is not an object"))
    named = HOOK_FILE.search(str(wired.get("command") or ""))
    timeout = wired.get("timeout")
    return {"event": event, "matcher": matcher, "file": named.group(1) if named else None,
            "timeout": timeout if isinstance(timeout, int) and not isinstance(timeout, bool) else None}


def hooks_of(event: str, entries: object) -> list[dict[str, Any]]:
    """The hooks of one event, entry by entry, as the settings list them."""
    if not isinstance(entries, list):
        raise UnreadableError(NOT_HOOKS.format(f"{event} is not a list"))
    found = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("hooks"), list):
            raise UnreadableError(NOT_HOOKS.format(f"an entry of {event} has no list of hooks"))
        matcher = entry.get("matcher")
        found.extend(hook_of(event, matcher if isinstance(matcher, str) and matcher else None, wired) for wired in entry["hooks"])
    return found


@unreadable_on_disk_error
class AgentFiles:
    """The agents of the stage, as their briefs and the job card say them."""

    def __init__(self, app: DataApp) -> None:
        self._root = app.root

    def all(self) -> list[dict[str, str]]:
        """The lead, the four helpers and the judge, in that order. A brief or a card that cannot be read makes the whole list
        UnreadableError: a list that leaves one out would look like a team that is smaller than it is."""
        try:
            settings = agent_run.read_run_config(self._root)
        except agent_run.RunConfigError as problem:
            raise UnreadableError(str(problem)) from problem
        lead = self._lead(settings["model"])
        return [lead] + [self._brief(name) for name in agent_run.HELPERS] + [self._judge()]

    def skills(self) -> dict[str, list[str]]:
        """The skills each agent's brief tells it to read, by agent: the skills of `.claude/skills/` the brief names in backticks, in the
        brief's order. The lead is the skill premarket-run: it reads itself first, then the skills it routes to. The judge reads none. A
        brief that cannot be read, or is bigger than the biggest that is read whole, makes the whole answer UnreadableError: a list that
        leaves one out would look like an agent that reads fewer skills than it does."""
        folders = skill_names(self._root)
        routed = [name for name in skills_named(self._body("skills", LEAD, "SKILL.md"), folders) if name != LEAD]
        found = {LEAD: [LEAD, *routed]}
        found.update({name: skills_named(self._body("agents", f"{name}.md"), folders) for name in agent_run.HELPERS})
        found[JUDGE] = []
        return found

    def _body(self, *parts: str) -> str:
        """What a file under .claude/ says after its front matter."""
        text = read_whole(self._root.joinpath(".claude", *parts), SKILLS_BYTES, "the skills the agents read")
        return lab_module.front_matter(text)[1]

    def _front(self, *parts: str) -> dict[str, Any]:
        """The front matter of one file under .claude/."""
        meta, _ = lab_module.front_matter(read_head(self._root.joinpath(".claude", *parts), BRIEF_BYTES))
        return meta

    def _lead(self, model: str) -> dict[str, str]:
        """The lead is the skill: the tools it may use are what a run is allowed, and its model is the job card's."""
        meta = self._front("skills", LEAD, "SKILL.md")
        return {"name": LEAD, "does": does_of(str(meta.get("description") or "")), "model": model,
                "tools": ", ".join(agent_run.ALLOWED_TOOLS)}

    def _brief(self, name: str) -> dict[str, str]:
        """A helper as its brief says it."""
        meta = self._front("agents", f"{name}.md")
        return {"name": name, "does": does_of(str(meta.get("description") or "")), "model": str(meta.get("model") or ""),
                "tools": tools_of(meta)}

    def _judge(self) -> dict[str, str]:
        """The judge marks drafts in the evals; it is not a helper of the lead."""
        brief = self._brief(JUDGE)
        brief["does"] = JUDGE_DOES
        return brief

    def checks(self) -> dict[str, list[dict[str, str]]]:
        """The checks that go to each helper's stream, by helper, each as its id and its name, in the order the engine runs them. Which
        check goes to which stream is the engine's: the `STREAM` of each check in its registry (premarket/checks), which is also the stream
        the evidence sheet writes for it and the slice of each helper is cut by (premarket/pipeline/slices.py). A helper no check goes to
        has
        none."""
        found: dict[str, list[dict[str, str]]] = {name: [] for name in agent_run.HELPERS}
        for module in CHECKS:
            if module.STREAM in found:
                found[module.STREAM].append({"id": module.CHECK_ID, "name": module.NAME})
        return found

    def judging(self) -> dict[str, Any]:
        """How the judge marks a draft, as `./pm judge` reads it: how many independent calls grade each draft (`runs` of config/judge.json:
        the majority stands) and the questions of the rubric it answers of each, in the rubric's order. Settings or a rubric the judge
        cannot use make the whole answer UnreadableError, in the judge's own sentence."""
        try:
            settings = judge_module.read_settings(self._root / "config" / judge_module.CONFIG_FILE, self._root)
            rubric = judge_module.read_rubric(self._root / settings["rubric"], self._root)
        except judge_module.JudgeError as problem:
            raise UnreadableError(str(problem)) from problem
        return {"votes": settings["runs"], "questions": [{"id": one["id"], "question": one["question"]} for one in rubric["criteria"]]}

    def hooks(self) -> list[dict[str, Any]]:
        """The hooks `.claude/settings.json` wires, one for each command, in the file's own order of events and entries: its event, the
        matcher of its entry, the file of .claude/hooks/ its command runs and its timeout. None of them is run or changed. Settings that are
        not there, that cannot be read, or hold hooks in another shape make the whole answer UnreadableError: a list that left one out would
        look like a wall that is not there. Settings with no hooks give an empty list."""
        path = self._root / ".claude" / "settings.json"
        settings = read_object(path)
        if settings is None:
            raise UnreadableError(f"{path.name} is not there, so the hooks that guard the agents cannot be told.")
        wired = settings.get("hooks", {})
        if not isinstance(wired, dict):
            raise UnreadableError(NOT_HOOKS.format("`hooks` is not an object"))
        return [hook for event, entries in wired.items() for hook in hooks_of(event, entries)]
