"""Attacks on the sandbox: the copy is a person's own scratch folder. Nothing secret goes into it, nothing done in it comes out, a request
cannot point it at another folder or give the engine words of its own, and a copy made again while a person changes something breaks
nothing. A closed terminal (SIGHUP), which stops the App and takes its copy away, is held by tests/test_server.py."""
from __future__ import annotations

import json
import os
import stat
import threading
import urllib.parse
from collections.abc import Callable
from pathlib import Path
from types import TracebackType

import pytest
import support
from attacking_support import JOIN_SECONDS, ZED, Attacked, desk_under_attack, holding, put_link, refused_as
from deciding_support import ANALYST, run_checks
from desk_support import CANARY, PORT, PRACTICE, snapshot

from desk.core.context import open_context
from desk.settings import SANDBOX, Settings

SECRETS = (".env", ".env.local", ".env.production", "config/.env", "inputs/practice/.env", "premarket/.env.local", ".netrc", ".npmrc",
           ".pypirc", "id_rsa", ".ssh/id_ed25519", ".aws/credentials", ".git/config", ".git-credentials", ".claude/settings.local.json")
ENGINE_TOOLS = ("/api/checks", "/api/tests/score", "/api/tests/path", "/api/sandbox/saved-run")     # the tools that run the engine
RESETS = 3


def test_no_file_that_keeps_a_secret_by_its_name_is_copied(sandbox_desk: Attacked) -> None:
    for name in SECRETS:
        (sandbox_desk.source / name).parent.mkdir(parents=True, exist_ok=True)
        (sandbox_desk.source / name).write_text(f"token = {CANARY}\n", encoding="utf-8")
    second = open_context(Settings(root=sandbox_desk.source, mode=SANDBOX, port=PORT))
    try:
        assert holding(CANARY, second.sandbox.folder) == []
    finally:
        second.stop()


def test_the_sandbox_folder_is_its_owners_alone_and_is_not_in_the_repo(sandbox_desk: Attacked) -> None:
    folder = sandbox_desk.app.sandbox.folder
    assert stat.S_IMODE(os.stat(folder).st_mode) & 0o077 == 0
    assert not folder.is_symlink()
    for repo in (sandbox_desk.source.resolve(), support.REPO_ROOT.resolve()):
        assert repo not in [folder.resolve(), *folder.resolve().parents]


def test_a_reset_cannot_be_pointed_at_another_folder(sandbox_desk: Attacked) -> None:
    desk, other = sandbox_desk, sandbox_desk.tmp / "elsewhere"
    (other / "config").mkdir(parents=True)
    (other / "config" / "people.json").write_text(json.dumps({"people": [{"name": CANARY, "role": "aomc_analyst"}]}), encoding="utf-8")
    kept, source = snapshot(other), snapshot(desk.source)
    claims = {"root": str(other), "source": str(other), "from": str(other), "path": str(other), "repo": str(other)}
    answer = desk.post("/api/sandbox/reset?root={}".format(urllib.parse.quote(str(other), safe="")), {**claims, "by": ANALYST})
    assert answer.status_code == 200, answer.text
    assert holding(CANARY, desk.app.sandbox.folder) == []
    assert (snapshot(other), snapshot(desk.source)) == (kept, source)


def test_a_sandbox_tool_takes_no_words_for_the_engine_from_the_request(sandbox_desk: Attacked) -> None:
    desk = sandbox_desk
    outside = desk.outside()
    kept, source = snapshot(outside), snapshot(desk.source)
    for at in (f"--runs-dir={outside}", f"07:45 --runs-dir {outside}", f"07:45;touch {outside}/made", "07:45\n--until",
               ["07:45", "--runs-dir", str(outside)], {"at": "07:45"}, 745):
        refused_as(desk.post("/api/checks", {"day": PRACTICE, "by": ANALYST, "at": at}), (400, "bad_at"), about=at)
    extra = {"runs_dir": str(outside), "inputs_dir": str(outside), "root": str(outside), "args": ["--runs-dir", str(outside)],
             "until": f"6 --runs-dir {outside}", "phase": f"pre-open --runs-dir {outside}"}
    for path in ENGINE_TOOLS:
        desk.post(path, {**extra, "day": PRACTICE, "by": ANALYST})
    assert (snapshot(outside), snapshot(desk.source)) == (kept, source)


class AskedFor:
    """The App's write lock, watched: `asked` is set when a thread other than the one making the copy again asks for the lock while the
    copy is being made, so a test knows, without waiting on a clock, that a change came in the middle of a reset."""

    def __init__(self, lock: threading.RLock, resetting: threading.Event, asked: threading.Event, resetter: list[int]) -> None:
        self._lock, self._resetting, self._asked, self._resetter = lock, resetting, asked, resetter

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        """The lock asked for as a change asks for it: waiting `timeout` seconds at most (desk/core/changes.py)."""
        if self._resetting.is_set() and threading.get_ident() not in self._resetter:
            self._asked.set()
        return self._lock.acquire(blocking, timeout)

    def release(self) -> None:
        self._lock.release()

    def __enter__(self) -> bool:
        return self.acquire()

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None) -> None:
        self.release()


def test_a_change_made_while_the_copy_is_made_again_breaks_nothing_and_never_reaches_the_repo(sandbox_desk: Attacked,
                                                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    desk, source = sandbox_desk, snapshot(sandbox_desk.source)
    resetting, asked, resetter = threading.Event(), threading.Event(), []
    make_next: Callable[[], Path] = desk.app.sandbox.make_next

    def made_while_a_change_waits() -> Path:
        """Make the copy again only once a change has asked for the lock the reset holds: each reset has a change in its middle. The
        threads that serve requests are used again, so only this reset's own thread is the resetter."""
        resetter[:] = [threading.get_ident()]
        resetting.set()
        assert asked.wait(JOIN_SECONDS), "no change came while the copy was made again"
        return make_next()

    monkeypatch.setattr(desk.app.sandbox, "make_next", made_while_a_change_waits)
    monkeypatch.setattr(desk.app, "write_lock", AskedFor(desk.app.write_lock, resetting, asked, resetter))
    statuses: list[int] = []

    def change(number: int) -> None:
        assert resetting.wait(JOIN_SECONDS), "the copy was never made again"
        name = f"Person {number}"
        statuses.append(desk.put("/api/desk", {"name": name, "role": "engineer", "by": name}).status_code)

    resets = []
    for number in range(RESETS):
        resetting.clear()
        asked.clear()
        writer = threading.Thread(target=change, args=(number,))
        writer.start()
        resets.append(desk.post("/api/sandbox/reset", {"by": ANALYST}).status_code)
        writer.join(JOIN_SECONDS)
        assert not writer.is_alive(), "a change made while the copy was made again never answered"
    assert resets == [200] * RESETS
    assert len(statuses) == RESETS
    assert set(statuses) - {200, 409} == set()
    assert snapshot(desk.source) == source
    assert isinstance(desk.json_of("config/people.json")["people"], list)
    desk.whole_lines()
    assert [path.name for path in desk.app.sandbox.folder.iterdir()] == [desk.root.name]


def test_no_write_in_the_sandbox_goes_through_a_link_back_to_what_the_repo_keeps(own_repo: Path, tmp_path: Path) -> None:
    """A repo whose runs/ and notes are links to folders kept elsewhere: the copy never follows them, so no write goes through."""
    kept_elsewhere = tmp_path / "kept_elsewhere"
    for name in ("runs", "notes"):
        (kept_elsewhere / name).mkdir(parents=True)
        (kept_elsewhere / name / "marker.json").write_text(json.dumps([CANARY]), encoding="utf-8")
    put_link(kept_elsewhere / "runs", own_repo / "runs")
    put_link(kept_elsewhere / "notes", own_repo / "feedback" / "notes")
    with desk_under_attack(own_repo, SANDBOX, tmp_path) as desk:
        kept, source = snapshot(kept_elsewhere), snapshot(desk.source)
        run_checks(desk.app)
        changes = (desk.post("/api/notes", desk.note_body()), desk.put("/api/desk", ZED),
                   desk.post("/api/board/decision", desk.board_body(desk.a_market_to_decide())))
        assert [answer.status_code for answer in changes] == [200] * len(changes)
        assert (snapshot(kept_elsewhere), snapshot(desk.source)) == (kept, source)
