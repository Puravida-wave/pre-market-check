"""The area `tools` (desk/api/tools.py), the sandbox's copy when the repo it is made from will not give a file: one that becomes a link in
the moment between the copy looking at its folder and opening it, a file that may not be read, a folder that may not be listed. A reset
(POST /sandbox/reset) is refused naming the file and keeps the old copy as it was; a first copy (the App's context, and the command that
starts the App) is not made, says it in one sentence and leaves no folder behind; a file that is a link when its folder is looked at is
left out and the copy is made.

The race is run for real: a second thread turns the file into a link while the copy waits between looking and opening, the two meeting at
a barrier, so it happens at that moment on every run and never by luck of timing. Every test works on a copy of the repo of its own,
because it changes the repo the sandbox copies from."""
from __future__ import annotations

import os
import threading
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest import mock

import httpx
import pytest
from deciding_support import ANALYST, change, run_checks
from desk_support import DESK_LOG, PORT, PRACTICE, changed_between, desk_log, files_of, folders_made, locked, refused
from fastapi.testclient import TestClient

from desk.core.context import DeskContext, open_context
from desk.main import Serving, serve
from desk.settings import SANDBOX, Settings
from desk.sources.sandbox import SandboxError

RESET = "/api/sandbox/reset"
THRESHOLDS = "config/thresholds.json"      # the file the race and the lock spoil, as the repo names it and as a refusal must name it
FOLDER = "inputs/best_case"
OUTSIDE = "text of the file outside the repo"
NOT_RESET = "Nothing was reset."
MEET_SECONDS = 60.0                        # how long one side of the race waits for the other: a loaded machine is slow, never this slow
REAL_OPEN = os.open


@pytest.fixture
def settings(own_repo: Path) -> Settings:
    """The App over a copy of the repo of this test's own, in sandbox mode."""
    return Settings(root=own_repo, mode=SANDBOX, port=PORT)


@pytest.fixture
def outside(tmp_path: Path) -> Path:
    """A file outside the repo, with a text a test can look for."""
    path = tmp_path / "outside.txt"
    path.write_text(OUTSIDE, encoding="utf-8")
    return path


# ---- the race --------------------------------------------------------------------------------------------------------------------------
class LinkRace:
    """A racer that turns `victim` into a link to `outside` in the moment the race is about: after the copy has looked at the victim's
    folder and before it opens the file. The copy's first os.open of the victim meets the racer at a barrier and waits there until the
    racer has made the swap; every other os.open goes straight through."""

    def __init__(self, victim: Path, outside: Path) -> None:
        self.victim, self.outside = str(victim), str(outside)
        self.spellings = {self.victim, str(victim.resolve())}     # the command resolves the repo's folder, the context takes it as given
        self.meeting = threading.Barrier(2, timeout=MEET_SECONDS)
        self.met, self.swapped = threading.Event(), threading.Event()

    def opening(self, path: Any, flags: int, *rest: Any, **named: Any) -> int:  # noqa: ANN401 - os.open's own arguments, passed on
        """os.open, as the copy calls it: the victim's first opening waits for the racer."""
        if os.fspath(path) in self.spellings and not self.met.is_set():
            self.met.set()
            self.meeting.wait()
            if not self.swapped.wait(MEET_SECONDS):
                raise AssertionError("the racer met the copy and never swapped the file")
        return REAL_OPEN(path, flags, *rest, **named)

    def run(self) -> None:
        """The racer's thread: wait for the copy at the barrier, then swap the file for a link. A copy that never opens the victim breaks
        the barrier (link_when_opened does it), and the racer leaves."""
        try:
            self.meeting.wait()
        except threading.BrokenBarrierError:
            return
        os.unlink(self.victim)
        os.symlink(self.outside, self.victim)
        self.swapped.set()


@contextmanager
def link_when_opened(victim: Path, outside: Path) -> Iterator[LinkRace]:
    """While the block runs, the racer waits in its own thread to turn `victim` into a link to `outside` at the copy's first opening of it.
    After the block, the race must have happened: a test that never raced proves nothing."""
    race = LinkRace(victim, outside)
    racer = threading.Thread(target=race.run, name="racer", daemon=True)
    with mock.patch.object(os, "open", race.opening):
        racer.start()
        try:
            yield race
        finally:
            race.meeting.abort()          # lets a racer the copy never met leave; after a meeting it changes nothing
            racer.join(MEET_SECONDS)
    assert not racer.is_alive(), "the racer did not finish"
    assert race.swapped.is_set(), "the copy never opened the file the race is about"


def spoiled(how: str, root: Path, outside: Path) -> AbstractContextManager[Any]:
    """config/thresholds.json of the repo at `root`, spoiled for the length of a block: it becomes a link while the copy is made, or it may
    not be read at all."""
    return link_when_opened(root / THRESHOLDS, outside) if how == "link" else locked(root / THRESHOLDS)


# ---- a reset -----------------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Copy:
    """The sandbox's copy as a reset finds it: its files, how many times it was made again, and when it was made as GET /meta says it."""

    files: dict[str, bytes]
    generation: int
    made_at: str


def copy_now(client: TestClient, context: DeskContext) -> Copy:
    return Copy(files_of(context.root), context.sandbox.generation, client.get("/api/meta").json()["sandbox"]["made_at"])


def reset(client: TestClient, context: DeskContext) -> httpx.Response:
    return change(client, context, "POST", RESET, {"by": ANALYST})


def places_of_this_machine(context: DeskContext) -> set[str]:
    """Every way this machine's folders of the launch can be written down: the repo, the sandbox's folder and its copy."""
    sandbox = context.sandbox
    return {str(sandbox.source), str(Path(sandbox.source).resolve()), str(sandbox.folder), sandbox.given, str(context.root)}


def refused_and_kept(client: TestClient, context: DeskContext, before: Copy, answer: httpx.Response, named: str) -> None:
    """The reset was refused naming the file by its place in the repo, in words that hold no folder of this machine, and the old copy is as
    it was: only its desk log took a line, it was not made again, nothing half made is left beside it, and it still has its run."""
    message = refused(answer, 409, "reset_failed")
    assert named in message
    assert message.endswith(NOT_RESET), message
    assert [place for place in places_of_this_machine(context) if place in answer.text] == []
    now = copy_now(client, context)
    assert changed_between(before.files, now.files) == [DESK_LOG]
    assert (now.generation, now.made_at) == (before.generation, before.made_at)
    assert [path.name for path in context.sandbox.folder.iterdir()] == [context.root.name]
    assert client.get(f"/api/morning?day={PRACTICE}").json()["morning"]["has_run"] is True


def test_a_reset_raced_by_a_link_is_refused_naming_the_file_and_the_old_copy_is_as_it_was(client: TestClient, context: DeskContext,
                                                                                           settings: Settings, outside: Path) -> None:
    original = (settings.root / THRESHOLDS).read_bytes()
    run_checks(context)
    before = copy_now(client, context)
    with link_when_opened(settings.root / THRESHOLDS, outside):
        answer = reset(client, context)
    refused_and_kept(client, context, before, answer, THRESHOLDS)
    (settings.root / THRESHOLDS).unlink()
    (settings.root / THRESHOLDS).write_bytes(original)
    assert reset(client, context).status_code == 200


def test_what_the_link_leads_to_is_never_copied_in_the_files_place(client: TestClient, context: DeskContext, settings: Settings,
                                                                   outside: Path) -> None:
    with link_when_opened(settings.root / THRESHOLDS, outside):
        reset(client, context)
    copied = [path for path in context.sandbox.folder.rglob("*") if path.is_file() and not path.is_symlink()]
    assert copied
    assert [path for path in copied if OUTSIDE in path.read_text(encoding="utf-8", errors="replace")] == []


def test_a_raced_reset_is_one_blocked_line_on_the_desk_log_naming_the_file(client: TestClient, context: DeskContext, settings: Settings,
                                                                          outside: Path) -> None:
    with link_when_opened(settings.root / THRESHOLDS, outside):
        reset(client, context)
    lines = desk_log(context.root)
    assert [(line["actor"], line["kind"], line["blocked"]) for line in lines] == [(ANALYST, "blocked", True)]
    assert THRESHOLDS in lines[0]["text"]


@pytest.mark.parametrize("named", [THRESHOLDS, FOLDER])
def test_a_reset_from_a_repo_that_cannot_be_read_is_refused_naming_it_and_the_old_copy_is_kept(client: TestClient, context: DeskContext,
                                                                                                settings: Settings, named: str) -> None:
    run_checks(context)
    before = copy_now(client, context)
    with locked(settings.root / named):
        answer = reset(client, context)
    refused_and_kept(client, context, before, answer, named)


# ---- a first copy ------------------------------------------------------------------------------------------------------------------
class Unbound:
    """The socket of a launch, in a test that binds no port: it says the port the App is on, and closing it does nothing."""

    def getsockname(self) -> tuple[str, int]:
        return "127.0.0.1", PORT

    def close(self) -> None:
        """Nothing was bound, so nothing is closed."""


def binds_nothing(_port: int) -> Unbound:
    return Unbound()


def stops_at_once(serving: Serving, *_rest: object) -> int:
    """serve_until_stopped for a test: an App that did start stops at once, as Ctrl+C would stop it, so a copy that should have been
    refused fails the test instead of serving."""
    serving.stop()
    return 0


@pytest.mark.parametrize("how", ["link", "no-permission"])
def test_a_first_copy_that_cannot_be_made_makes_no_app_and_leaves_no_folder(settings: Settings, outside: Path, how: str) -> None:
    made, watching = folders_made()
    with watching, spoiled(how, settings.root, outside), pytest.raises(SandboxError) as caught:
        open_context(settings)
    assert THRESHOLDS in str(caught.value)
    assert made
    assert [folder for folder in made if Path(folder).exists()] == []


@pytest.mark.parametrize("how", ["link", "no-permission"])
def test_the_command_says_it_in_one_sentence_and_starts_nothing(settings: Settings, outside: Path, how: str,
                                                                monkeypatch: pytest.MonkeyPatch,
                                                                capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr("desk.main.listening_socket", binds_nothing)
    monkeypatch.setattr("desk.main.serve_until_stopped", stops_at_once)
    made, watching = folders_made()
    with watching, spoiled(how, settings.root, outside):
        code = serve(["--root", str(settings.root), "--port", str(PORT), "--no-open"])
    said = capsys.readouterr().err
    assert code == 2
    assert THRESHOLDS in said
    assert len(said.strip().splitlines()) == 1, said
    assert made
    assert [folder for folder in made if Path(folder).exists()] == []


def test_a_file_that_is_a_link_when_its_folder_is_looked_at_is_left_out_and_the_copy_is_made(settings: Settings, outside: Path) -> None:
    (settings.root / "inputs" / PRACTICE / "a_link.csv").symlink_to(outside)
    context = open_context(settings)
    try:
        assert not os.path.lexists(context.root / "inputs" / PRACTICE / "a_link.csv")
        assert (context.root / "inputs" / PRACTICE / "alerts_check.csv").is_file()
    finally:
        context.stop()
