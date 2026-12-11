"""The guard's decision about a shell command: an exact list of engine commands and one test command, and the commands only a person runs.
Anything that is not on the list is refused: a command nobody listed does not run."""
from .refusal import block
from .rules import ALLOWED_SHELL, DAY_COMMANDS, PERSON_COMMANDS, PERSON_ONLY


def judge_shell(args):
    """Refuse a command that is a person's, or that is not on the list of engine commands. Returns when the command may go on to the
    permission rules."""
    command = (args.get("command") or "").strip()
    for pattern, reason in PERSON_ONLY + PERSON_COMMANDS:
        if pattern.search(command):
            block(reason)
    if not ALLOWED_SHELL.fullmatch(command):
        block("only the engine commands may run: 'python3 -m premarket steps|checks', "
              "'python3 -m premarket run|%s <day>', 'usage', 'handover' and "
              "'python -m unittest discover -s tests'. `run <day>` also takes `--until 1` to `--until 6`. Nothing may "
              "follow a command: no `2>&1`, no pipe, no `;` and no `&&`. " % "|".join(DAY_COMMANDS) +
              "Ask a person to run anything else. Command was: " + command[:200])
