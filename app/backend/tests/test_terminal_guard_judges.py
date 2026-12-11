"""POST /terminal runs no line unless the guard hook is known to judge one: the verdict the agents' start asks of it
(premarket/launch/headless.py
`refusal_problem`: it refuses a call to the web and allows the engine) is asked before a line is, and asked again only when the hook's
file changed. A hook that allows whatever it is given, an empty one included, refuses every line with one plain sentence (403
`refused_by_guard`), and nothing runs.

The hooks here are written into the App's own copy (the sandbox's, or the repo copy of the test in real mode), never into the repo's."""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from deciding_support import ANALYST
from desk_support import DESK_LOG, PRACTICE, done, refused
from premarket.launch import headless
from processes_support import Desk, desk_of
from stand_in import StandIn

from desk.settings import Settings
from desk.sources import terminal as terminal_source

STEPS = "python3 -m premarket steps"
CANNOT_JUDGE = "No line runs while the guard hook cannot judge one: "
ALLOWS_ALL = {"empty": "", "exits 0": "import sys\nsys.exit(0)\n", "reads and allows": "import sys\nsys.stdin.read()\n"}


@pytest.fixture(params=["sandbox", "real"])
def desk(request: pytest.FixtureRequest, settings: Settings, real_settings: Settings) -> Iterator[Desk]:
    """The App in each mode, asking the copy's own guard hook."""
    with desk_of(settings if request.param == "sandbox" else real_settings, StandIn(real_guard=True)) as opened:
        yield opened


def type_line(desk: Desk, line: str) -> httpx.Response:
    return desk.post("/api/terminal", {"day": PRACTICE, "line": line, "by": ANALYST})


def guard_of(desk: Desk) -> Path:
    return desk.root / ".claude" / "hooks" / "guard.py"


@pytest.mark.parametrize("hook", sorted(ALLOWS_ALL))
def test_a_guard_hook_that_allows_whatever_it_is_given_refuses_every_line_and_nothing_runs(desk: Desk, hook: str) -> None:
    guard_of(desk).write_text(ALLOWS_ALL[hook], encoding="utf-8")
    before = desk.tree()
    message = refused(type_line(desk, STEPS), 403, "refused_by_guard")
    assert message.startswith(CANNOT_JUDGE + "The guard hook did not refuse a test call to the web (exit 0)."), message
    assert {path for path, digest in desk.tree().items() if before.get(path) != digest} <= {DESK_LOG}
    assert [line["blocked"] for line in desk.lines() if line["kind"] == "terminal"] == [True]


def test_the_verdict_is_asked_once_for_a_hook_and_again_when_its_file_changes(desk: Desk, monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[Path] = []
    real = headless.refusal_problem

    def counted(lab: object, executable: str | None = None) -> str | None:
        asked.append(guard_of(desk))
        return real(lab, executable)

    monkeypatch.setattr(headless, "refusal_problem", counted)
    assert done(type_line(desk, STEPS))["exit"] == 0
    assert done(type_line(desk, STEPS))["exit"] == 0
    assert len(asked) == 1
    kept = guard_of(desk).read_text(encoding="utf-8")
    guard_of(desk).write_text("", encoding="utf-8")
    assert refused(type_line(desk, STEPS), 403, "refused_by_guard").startswith(CANNOT_JUDGE)
    assert len(asked) == 2
    guard_of(desk).write_text(kept, encoding="utf-8")
    assert done(type_line(desk, STEPS))["exit"] == 0
    assert len(asked) == 3


def test_a_hook_that_changes_while_it_judges_a_line_is_asked_again_before_the_line_runs(desk: Desk,
                                                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    assert done(type_line(desk, STEPS))["exit"] == 0           # the verdict on the hook as it ships is kept
    real = terminal_source.ask_once

    def emptied_meanwhile(*args: object, **kwargs: object) -> object:
        answer = real(*args, **kwargs)
        guard_of(desk).write_text("", encoding="utf-8")       # the hook that judged the line is gone by the time it would run
        return answer

    monkeypatch.setattr(terminal_source, "ask_once", emptied_meanwhile)
    assert refused(type_line(desk, STEPS), 403, "refused_by_guard").startswith(CANNOT_JUDGE)
