"""The guard's decision about a write: where the agent may write, in a run nobody watches and at the keyboard. Inside runs/ its findings,
pack and drafts; outside it only the files on the lists in rules.py, and the job card with a person's yes."""
import os

from .paths import inside
from .refusal import block
from .rules import AGENT_BRIEFS, AGENT_CODE, AGENT_OUTPUTS, DESK_OWNS, PATH_ARGUMENTS, PERSON_APPROVES, SKILL_DATA, SKILL_DATA_REASON


def written_path(tool, args):
    """The file a writing tool acts on: notebook_path for a notebook, file_path for the others. A call that names two different files is
    refused, because the tool and the hook could read it differently."""
    wanted = PATH_ARGUMENTS.get(tool, "file_path")
    path = args.get(wanted)
    others = [args.get(name) for name in ("file_path", "notebook_path") if name != wanted and args.get(name)]
    if not isinstance(path, str) or not path:
        block("the tool call has no file path.")
    if any(other != path for other in others):
        block("the call names two different files, so it is not clear which one it would write. Name one file.")
    return path


def is_the_card(project, path, relative):
    """True when path is the job card in the exact spelling the "ask" rule names: the project's own agent.json, letter for letter, in
    the folder as the project is spelled, with the file's name as the last word of the path (no trailing slash, no other ending)."""
    if path.replace("\\", "/").split("/")[-1] != relative:
        return False
    path = os.path.expanduser(path)
    return os.path.realpath(path if os.path.isabs(path) else os.path.join(project, path)) == os.path.join(project, relative)


def judge_write(tool, args, project, nobody):
    """Refuse a write to a place that is not the agent's. Returns when the write may go on to the permission rules."""
    path = written_path(tool, args)
    relative = inside(project, path)
    if relative is None:
        block("The agent writes inside this project only. Path was: " + path)
    if relative == "runs" or relative.startswith("runs/"):
        if not AGENT_OUTPUTS.fullmatch(relative):
            block("inside runs/ the agent writes only findings.json, readiness_pack.md and "
                  "drafts/<owner>.md. The engine writes everything else. Path was: " + path)
        return
    if relative in AGENT_CODE or relative in AGENT_BRIEFS:
        if nobody:
            block("a run that nobody watches does not change the check, its test, the skill or the helpers' briefs. "
                  "The engine and the agent would run them with nobody to read the change. A person builds them "
                  "in Claude Code. Path was: " + path)
        return
    for folder, reason in DESK_OWNS:
        if relative == folder or relative.startswith(folder + "/"):
            block(reason)
    if SKILL_DATA.fullmatch(relative):
        block(SKILL_DATA_REASON)
    # The "ask" rule names agent.json by its exact spelling, so only that spelling goes through to it: AGENT.JSON, and the project
    # folder in other letters, are the same file on a disk that ignores case and are not what the rule names.
    if relative in PERSON_APPROVES:
        if nobody:
            block("a run that nobody watches does not change the job card. It holds the model and the limits of the run itself, "
                  "and nobody is there to say yes. Path was: " + path)
        if not is_the_card(project, path, relative):
            block("Write the job card as agent.json, exactly so and inside the project folder: the question to a person is asked "
                  "for that exact file. Path was: " + path)
        return
    block("'%s' is not on the list of files the agent may write. The list is the borrow check and its "
          "test, the skill and the four helpers, the job card with a person's yes, and the agent's own "
          "findings, pack and drafts under runs/. A person changes everything else, or adds a file to the list in "
          ".claude/hooks/guard.py." % relative)
