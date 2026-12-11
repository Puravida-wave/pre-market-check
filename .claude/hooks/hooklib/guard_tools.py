"""The guard's decisions about the tool itself, before it looks at what the tool is asked to do: connectors, the helpers' limits, the tools a run
nobody watches may use, and which helpers a run may start. Each decision refuses by `block`."""
import os
import re

from .rules import DELEGATE_TOOLS, COUNT_WORDS, NOT_HELPERS, READ_TOOLS, RUN_TOOLS
from .refusal import block


def helper_names(project):
    """The helpers a run may start: the files of .claude/agents/ (their `name:` line, else the file's name), less the judge. Sorted.
    [] when the folder is not there."""
    folder = os.path.join(project, ".claude", "agents")
    try:
        files = sorted(entry for entry in os.listdir(folder) if entry.endswith(".md"))
    except OSError:
        return []
    names = []
    for entry in files:
        name = entry[:-3]
        try:
            with open(os.path.join(folder, entry), encoding="utf-8", errors="replace") as handle:
                head = handle.read(2000)
            found = re.match(r"---\r?\n(?:.*\r?\n)*?name:[ \t]*(\S+)", head)
            name = found.group(1) if found else name
        except OSError:
            pass
        if name not in NOT_HELPERS:
            names.append(name)
    return sorted(names)


def judge_tool(tool, args, project, helper, nobody):
    """Refuse a connector, a helper that does more than read, a tool a run nobody watches does not use, and a helper that is not
    one of the named ones. Returns when the tool itself may go on to be judged by what it asks."""
    if tool.startswith("mcp__"):
        block("connectors are switched off in this repo. The agent reads files and runs the engine, nothing else.")

    # A helper reads, searches and lists. It writes nothing, runs nothing and starts no helper, in every mode.
    if helper and tool not in READ_TOOLS:
        block("A helper only reads: it cannot write a file, run a command or start another helper, so tell the lead what you found and let "
              "the lead do the rest.")

    # A run nobody watches has nobody to ask, so it uses the tools it needs and no other: a tool nobody has judged is refused.
    if nobody and tool not in RUN_TOOLS:
        block("a run that nobody watches does not use the %s tool: it reads and searches this project, writes its own files, runs the "
              "engine and hands work to its four helpers. Ask a person if you need more." % (tool or "unnamed"))

    if tool in DELEGATE_TOOLS and nobody:
        named = helper_names(project)
        if args.get("subagent_type") not in named:
            asked = args.get("subagent_type")
            block("Only the %s named helpers may be started (%s), and %s is not one of them. Start one of them by name." % (
                COUNT_WORDS.get(len(named), len(named)), ", ".join(named) or "none",
                "'%s'" % asked if isinstance(asked, str) and asked else "no helper"))
