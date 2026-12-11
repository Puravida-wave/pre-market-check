"""A line a saved person types in the Terminal: one command the guard hook allows, run as a list of words with no shell, or a question to
Claude that the App starts itself with the helper's tools to read (desk/sources/terminal.py).

The checks come first: a saved person, a line, and nothing else at work on the day. Then the line is said on the desk log, under the
person's name, before anything is asked of it. Then it is judged: a question waits for the stage's switch and the runner's own checks, any
other line for the guard hook's yes, and then for every other day its words name to be free (`days_named`): a line typed on one day can
work on another, and it holds each day it names while it runs. A refusal after the line is said is a second line, blocked, with the
sentence that refused it. A line that runs is waited for with no lock held (desk/api/terminal.py), and its end is a second line with its
exit code and how long it took: so every line typed is in the desk log whether it ran or not, and the Terminal's history is read from
there."""
from __future__ import annotations

import itertools
import re
import shlex
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, NoReturn

from premarket.days.names import NAME
from premarket.practice.common import ApiError

from desk.services.tools import need_free
from desk.services.who import need_saved
from desk.services.words import LINE_ENDED, LINE_REFUSED, LINE_STOPPED, TYPED
from desk.sources.files import amount_text
from desk.sources.processes import CannotStartError
from desk.sources.terminal import Ran, Running
from desk.sources.unreadable import UnreadableError

if TYPE_CHECKING:
    from desk.core.context import DeskApp

LONGEST = 500              # characters a line may have
# A question, typed as Claude Code takes one: `claude -p "..."` or `claude -p '...'`, one quoted question with something in it and nothing
# else. Any other line that begins with `claude` is a line like the rest, and the guard hook refuses it.
QUESTION = re.compile(r'claude -p (?:"(?P<double>[^"]*\S[^"]*)"|\'(?P<single>[^\']*\S[^\']*)\')')
BAD_LINE = "Type one line of at most %d characters: %s. Nothing ran."
NOT_WORDS = "The line could not be split into words (%s). Nothing ran."
WHAT = "type a line in the Terminal"
ENGINE = ("-m", "premarket")      # the words after the program of a line that starts the engine


@dataclass(frozen=True)
class Typed:
    """A line a person typed: who, on which day, the line as typed (its ends trimmed) and as the log keeps it, without this machine."""

    who: str
    day: str
    line: str
    shown: str


def need_line(value: object) -> str:
    """The line, its ends trimmed. Refuses (400 `bad_line`) what is not text, an empty line and one over LONGEST characters."""
    line = value.strip() if isinstance(value, str) else None
    if line is None or not line or len(line) > LONGEST:
        why = "this is not text" if line is None else "this one is empty" if not line else f"this one has {len(line):d}"
        raise ApiError(400, "bad_line", BAD_LINE % (LONGEST, why))
    return line


def question_in(line: str) -> str | None:
    """The question of a line that is one, or None."""
    found = QUESTION.fullmatch(line)
    return None if found is None else found.group("double") or found.group("single")


def days_named(words: Sequence[str]) -> tuple[str, ...]:
    """The days a line of the engine names, once each, in the order typed: the words after its command up to its first option that are a
    day's name, as the engine takes a day (`python3 -m premarket run practice` names practice, `recheck sample_day practice` both). None
    for a line that does not start the engine."""
    if tuple(words[1:3]) != ENGINE:
        return ()
    given = itertools.takewhile(lambda word: not word.startswith("-"), words[4:])
    return tuple(dict.fromkeys(word for word in given if NAME.fullmatch(word)))


def refuse(app: DeskApp, typed: Typed, status: int, code: str, sentence: str) -> NoReturn:
    """Put the refusal of a line that was said on the desk log, blocked, and refuse the request with the same sentence."""
    app.store.add("person", typed.who, "terminal", LINE_REFUSED % sentence, blocked=True, scenario=typed.day, line=typed.shown)
    raise ApiError(status, code, sentence)


def started(app: DeskApp, typed: Typed, start: Callable[[], Running]) -> Running:
    """What `start()` began, or the refusal of a line whose program could not be started on this machine (503 `engine_not_started`)."""
    try:
        return start()
    except CannotStartError as problem:
        refuse(app, typed, 503, "engine_not_started", str(problem))


def asked(app: DeskApp, typed: Typed, question: str) -> Running:
    """Start a question, after the stage's switch (409 `agent_off`) and the runner's own checks (409 `agent_unavailable`), each with its own
    sentence, and with the job card's limits, which must be read (409 `unreadable`)."""
    stage = app.source.config.agent_stage()
    if not stage["enabled"]:
        refuse(app, typed, 409, "agent_off", stage["reason"])
    problem = app.processes.unavailable()
    if problem:
        refuse(app, typed, 409, "agent_unavailable", problem)
    try:
        limits = app.source.config.run_limits()
    except UnreadableError as unread:
        refuse(app, typed, 409, "unreadable", f"{unread} Nothing ran.")
    return started(app, typed, lambda: app.terminal.ask(typed.day, typed.who, question, limits, typed.shown))


def allowed(app: DeskApp, typed: Typed) -> Running:
    """Start a line the guard hook allows, as its words, holding every day it names. Refuses (403 `refused_by_guard`) with the hook's own
    sentence a line it refuses, and (409 `run_in_progress`, as `need_free` words it) a line that names a day other work is at work on."""
    refusal = app.terminal.refusal(typed.line)
    if refusal is not None:
        refuse(app, typed, 403, "refused_by_guard", refusal)
    try:
        words = shlex.split(typed.line)
    except ValueError as problem:
        refuse(app, typed, 400, "bad_line", NOT_WORDS % problem)
    named = days_named(words)
    for day in named:
        if day != typed.day:            # the day it was typed on was asked before the line was said
            try:
                need_free(app, day, WHAT)
            except ApiError as busy:
                refuse(app, typed, busy.status, busy.code, busy.message)
    return started(app, typed, lambda: app.terminal.run(typed.day, typed.who, words, typed.shown, named))


def begin_line(app: DeskApp, day: str, body: dict[str, Any]) -> tuple[Typed, Running]:
    """A saved person's line, checked, said on the desk log, judged and started: what the second half (`end_line`) needs."""
    who = need_saved(app, body)
    line = need_line(body.get("line"))
    need_free(app, day, WHAT)           # the day's one lock: no run, recheck, scheduler job or other line on it, nor the checks
    typed = Typed(who["name"], day, line, app.scrub(line))
    app.store.say(typed.who, "command", TYPED % typed.shown, scenario=day, line=typed.shown, starts="terminal")
    question = question_in(line)
    return typed, asked(app, typed, question) if question is not None else allowed(app, typed)


def end_line(app: DeskApp, typed: Typed, ran: Ran) -> dict[str, Any]:
    """Put how a line ended on the desk log, and answer it: what it printed (a question's answer), its last 64 KB, a question's cost, and
    the line's id in the App's list of processes."""
    if ran.stopped:
        text = LINE_STOPPED % (typed.shown, app.terminal.minutes, ran.exit)
    else:
        text = LINE_ENDED % (typed.shown, ran.exit, ran.seconds)
    app.store.add("person", typed.who, "terminal", text, scenario=typed.day, line=typed.shown, exit=ran.exit, seconds=ran.seconds)
    answer = {"ok": True, "line": typed.shown, "exit": ran.exit, "seconds": ran.seconds, "output": ran.output, "truncated": ran.truncated}
    return dict(answer, cost_usd=amount_text(ran.cost), process=ran.process) if ran.asked else dict(answer, process=ran.process)
