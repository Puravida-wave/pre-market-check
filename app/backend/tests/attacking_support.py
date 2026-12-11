"""What the attacks on the App share (tests/attacks/): the App in sandbox or real mode over a copy of the repo of the test's own, with the
desk's people saved, a look at the files before and after, and the checks each attack ends with, on FastAPI's TestClient; and what the
attacks name: the people of a desk, the limit and the market a change is about, the marks an attacker forges, the records a change may
write, and a look at the files whose bytes hold a text.

An attack sends what an attacker would send and ends with two things: the request was refused with the status and the code the contract
names, and no record was written. A refused change may leave lines on the desk log that say it was refused (blocked), and nothing else.
Where a record is written rightly, it carries exactly the person who was saved and nothing the request claimed beside.

The App is opened as tests/processes_support.py opens it (`desk_of`): the stand-in runs every process, so no attack starts Claude Code."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NamedTuple
from unittest import mock

import httpx
from deciding_support import ANALYST, TRADER, explained_by_the_agent, save_the_desk
from desk_support import CANARY, DESK_LOG, JSON, LIMIT, PORT, PRACTICE, UTC_STAMP, done, error_of, snapshot, strings_in
from fastapi.testclient import TestClient
from premarket.core.timeutil import parse_utc
from premarket.ledger import history
from premarket.practice.wall import TOKEN_HEADER
from processes_support import desk_of, save_people

from desk.core.context import DeskApp
from desk.settings import Settings

TIME_AROUND_NOW = 600            # seconds: a time the server wrote is this moment's, within this much
JOIN_SECONDS = 120               # how long a test waits for a thread it started, at most

ZED = {"name": "Zed Trader", "role": "execution_trader", "by": "Zed Trader"}   # a person who says who they are: a change that needs no run
MARKET = "XLON"
HISTORY = "history/history.db"      # the history the App adds each recorded change to: a database, read by its rows
BIG = 4242424242424242
MARKUP = '<script>alert("XSS-CANARY")</script>'
READS = ("/api/meta", "/api/version?day=practice", "/api/morning?day=practice", "/api/board?day=practice", "/api/feedback?day=practice",
         "/api/logs?day=practice", "/api/pipeline?day=practice", "/api/controls?day=practice", "/api/evals?day=practice",
         "/api/days/practice/file?path=borrow_check.csv", "/api/desk")
MARKS = ("1999-01-01", "99:99", str(BIG), "Forged Actor", "forged_source", "forged_kind", "FORGED-MARK")
STALE = "0" * 64                                         # a digest of nothing the server ever showed
LOCK_FILE = re.compile(r"runs/\.locks/[\w.-]+\.lock")    # the lock every writer of a record takes first, in the data and nowhere else
RECORD_FILES = ("config/people.json", "config/thresholds.json", "config/routing.json", "runs/practice/approvals.json",
                "runs/practice/board_decisions.json", "runs/practice/confirmations.json", "feedback/notes/practice.json")

# Every change the App takes, each with a body it could be asked with, the Terminal's line too. tests/attacks/test_log.py holds that this
# is every route of the App that is not a GET.
CHANGES = (("POST", "/api/board/decision", {"market": "XLON", "decision": "hold", "by": ANALYST}),
           ("POST", "/api/drafts/decision", {"draft": "Broker.md", "decision": "rejected", "by": ANALYST, "sha256": "x"}),
           ("POST", "/api/explanations/decision", {"item_id": "1:x", "decision": "confirmed", "by": ANALYST, "digest": "x"}),
           ("POST", "/api/notes", {"about": {"kind": "market", "id": "XLON"}, "text": "Seen.", "by": ANALYST}),
           ("PUT", "/api/settings", {"key": "borrow.min_approval_ratio", "value": 0.85, "by": ANALYST}),
           ("PUT", "/api/desk", {"name": TRADER, "role": "execution_trader", "by": TRADER}),
           ("POST", "/api/checks", {"by": ANALYST}), ("POST", "/api/tests/score", {"by": ANALYST}),
           ("POST", "/api/tests/path", {"by": ANALYST}), ("POST", "/api/agents", {"by": ANALYST}),
           ("POST", "/api/agents/stop", {"by": ANALYST}), ("POST", "/api/recheck", {"by": ANALYST}),
           ("POST", "/api/scheduler/start", {"by": ANALYST}), ("POST", "/api/scheduler/stop", {"by": ANALYST}),
           ("POST", "/api/sandbox/saved-run", {}), ("POST", "/api/sandbox/reset", {"by": ANALYST}),
           ("POST", "/api/terminal", {"line": "python3 -m premarket steps", "by": ANALYST}))
# The changes that take no day.
ABOUT_NO_DAY = ("/api/desk", "/api/settings", "/api/sandbox/reset", "/api/scheduler/start", "/api/scheduler/stop")
SANDBOX_TOOLS = tuple((path, body) for _, path, body in CHANGES if path.startswith("/api/sandbox/"))


def refused_as(answer: httpx.Response, *allowed: tuple[int, str], about: object = None) -> None:
    """The answer is one of these refusals, each (status, code), sent as JSON in the one refusal shape."""
    assert answer.status_code in [status for status, _ in allowed], (about, answer.status_code, answer.text[:300])
    assert answer.headers.get("content-type") == JSON, (about, answer.headers)
    assert (answer.status_code, error_of(answer)["code"]) in allowed, (about, answer.text[:300])


def written_now(stamp: str) -> None:
    """A time the server wrote: UTC as the engine writes it, and this moment's."""
    assert UTC_STAMP.fullmatch(stamp), stamp
    written = parse_utc(stamp)
    assert abs((datetime.now(UTC) - written).total_seconds()) < TIME_AROUND_NOW, stamp


def at_once(calls: Sequence[Callable[[], Any]]) -> list[Any]:
    """Make these calls at the same moment, each on a thread of its own released by one barrier, and give their answers in order."""
    gate, answers = threading.Barrier(len(calls)), [None] * len(calls)

    def go(number: int, ask: Callable[[], Any]) -> None:
        gate.wait(JOIN_SECONDS)
        answers[number] = ask()

    threads = [threading.Thread(target=go, args=(number, ask)) for number, ask in enumerate(calls)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(JOIN_SECONDS)
    assert None not in answers, "a call made at the same moment never answered"
    return answers


class Seen(NamedTuple):
    """What the files held ({path: (size, mtime_ns, sha256)}) and how many lines the desk log had, at one moment."""

    files: dict[str, tuple[int, int, str]]
    lines: int


def holds(path: str, needle: bytes) -> bool:
    """Whether a file's own bytes hold these bytes. A link holds nothing of its own, and neither does a file that is gone by now."""
    if os.path.islink(path):
        return False
    try:
        with open(path, "rb") as handle:
            return needle in handle.read()
    except FileNotFoundError:
        return False


def holding(text: str, folder: Path | str) -> list[str]:
    """The files under a folder whose bytes hold this text, as paths from the folder."""
    needle = text.encode("utf-8")
    paths = [os.path.join(here, name) for here, _, files in os.walk(str(folder)) for name in files]
    return sorted(os.path.relpath(path, str(folder)).replace(os.sep, "/") for path in paths if holds(path, needle))


@dataclass(frozen=True)
class Attacked:
    """The App under attack: its context, a client that asks it as a page of its own address does, the repo it was started from (the
    data's own folder in real mode), and the test's own folder, beside that repo."""

    app: DeskApp
    client: TestClient
    source: Path
    tmp: Path

    @property
    def root(self) -> Path:
        """The data's folder: the sandbox's copy, or the repo itself in real mode."""
        return Path(self.app.root)

    # ---- asking ----------------------------------------------------------------------------------------------------------------------
    def api(self, method: str, path: str, body: object = None, *, raw: bytes | None = None,
            headers: Mapping[str, str | None] | None = None) -> httpx.Response:
        """A request as the page sends it: a change is JSON with this launch's token. `raw` is sent as it is; a header of `headers` that is
        None is not sent at all, as `{TOKEN_HEADER: None}` sends a change with no token."""
        sent = {"Content-Type": "application/json", TOKEN_HEADER: self.app.token} if method != "GET" else {}
        content = raw if raw is not None else (json.dumps(body).encode("utf-8") if body is not None else None)
        given = {name: value for name, value in {**sent, **(headers or {})}.items() if value is not None}
        return self.client.request(method, path, content=content, headers=given)

    def get(self, path: str) -> httpx.Response:
        return self.api("GET", path)

    def post(self, path: str, body: object = None, **more: Any) -> httpx.Response:  # noqa: ANN401 - api's keywords
        return self.api("POST", path, {} if body is None else body, **more)

    def put(self, path: str, body: object, **more: Any) -> httpx.Response:  # noqa: ANN401 - api's keywords
        return self.api("PUT", path, body, **more)

    def read(self, path: str) -> Any:  # noqa: ANN401 - an answer's JSON
        """GET a path that must answer 200, and its JSON."""
        return done(self.get(path))

    # ---- what was written ------------------------------------------------------------------------------------------------------------
    def named(self, path: str) -> str:
        """A file as the tests say it: from the data's folder, or marked as a file of the repo the sandbox was copied from, or beside it."""
        real = os.path.join(os.path.realpath(os.path.dirname(path)), os.path.basename(path))
        for folder, prefix in ((self.root, ""), (self.source, "the repo: "), (self.tmp, "beside the repo: ")):
            base = os.path.realpath(folder)
            if real.startswith(base + os.sep):
                return prefix + os.path.relpath(real, base).replace(os.sep, "/")
        return real

    def log_records(self) -> list[dict[str, Any]]:
        """The lines of the desk log, each split off at a line feed and read as JSON."""
        path = self.root / DESK_LOG
        if not path.is_file():
            return []
        return [json.loads(line.decode("utf-8")) for line in path.read_bytes().split(b"\n") if line.strip()]

    def whole_lines(self) -> list[dict[str, Any]]:
        """The lines of the desk log, each proved one whole object, with no character a reader would split a line at."""
        path = self.root / DESK_LOG
        raw = path.read_bytes() if path.is_file() else b""
        assert raw == b"" or raw.endswith(b"\n"), "the desk log ends in the middle of a line"
        records = self.log_records()
        assert all(isinstance(record, dict) for record in records), records
        assert len(raw.decode("utf-8").splitlines()) == len(records), "a line of the desk log holds a character that ends a line"
        return records

    def seen(self) -> Seen:
        """Every file of the data and of the repo it came from as it is now, and the length of the desk log."""
        return Seen(snapshot(self.root, self.source), len(self.log_records()))

    def written_since(self, seen: Seen) -> list[str]:
        """The files that are new, gone or written since `seen` (its bytes, its size or its time)."""
        now = snapshot(self.root, self.source)
        return sorted({self.named(path) for path in set(seen.files) | set(now) if seen.files.get(path) != now.get(path)})

    def changed_since(self, seen: Seen) -> list[str]:
        """The files whose bytes differ since `seen`, the lock files of the records left out: one put back as it was is not among them."""
        now = snapshot(self.root, self.source)
        changed = {self.named(path) for path in set(seen.files) | set(now) if seen.files.get(path, ())[::2] != now.get(path, ())[::2]}
        return but_the_locks(sorted(changed))

    def files_holding(self, text: str) -> list[str]:
        """Every file of this test (the repo, the data, the sandbox's own folder, what lies beside them) that holds this text."""
        folders = [self.tmp, self.root] + ([self.app.sandbox.folder] if self.app.sandbox is not None else [])
        return sorted({self.named(os.path.join(folder, name)) for folder in folders for name in holding(text, folder)})

    def json_of(self, name: str) -> Any:  # noqa: ANN401 - a record as JSON
        return json.loads((self.root / name).read_text(encoding="utf-8"))

    def records(self, name: str) -> Any:  # noqa: ANN401 - a record as JSON
        """The records of one file of the data, or none when it is not there."""
        return self.json_of(name) if (self.root / name).is_file() else []

    def every_string_on_record(self) -> list[str]:
        """Every text in every record a person's change can write, and in every line of the desk log."""
        documents = [self.json_of(name) for name in RECORD_FILES if (self.root / name).is_file()] + self.log_records()
        return [text for document in documents for text in strings_in(document)]

    def text_of(self, name: str) -> str:
        """What a file of the data says: its text, or for the history every row it holds, as the history wrote them."""
        if name == HISTORY:
            with history.open_store(history.history_folder(self.root), create=False, read_only=True) as store:
                return "\n".join(row.body for row in store.rows())
        return (self.root / name).read_text(encoding="utf-8")

    # ---- the checks an attack ends with ----------------------------------------------------------------------------------------------
    def nothing_written(self, seen: Seen, about: object = None) -> None:
        assert self.written_since(seen) == [], about

    def no_record(self, seen: Seen, about: object = None) -> None:
        """Nothing was written but, at most, lines of the desk log that say something was refused."""
        assert but_the_locks(self.written_since(seen)) in ([], [DESK_LOG]), (about, self.written_since(seen))
        assert [line for line in self.log_records()[seen.lines:] if line.get("blocked") is not True] == [], about

    def only_written(self, seen: Seen, *names: str) -> None:
        assert but_the_locks(self.written_since(seen)) == sorted(names)

    def nothing_claimed_was_kept(self, seen: Seen) -> None:
        """No file that changed holds a value the request claimed beside what it was asked for: the history's rows included."""
        for name in self.written_since(seen):
            text = self.text_of(name)
            for mark in MARKS:
                assert mark not in text, (name, mark)

    # ---- what a request needs --------------------------------------------------------------------------------------------------------
    def outside(self) -> Path:
        """A folder beside the repo that holds what no answer may show and no request may change."""
        folder = self.tmp / "outside"
        folder.mkdir(exist_ok=True)
        for name in ("secret.csv", "secret.md", "secret.txt"):
            (folder / name).write_text(f"{CANARY},kept outside the repo\n", encoding="utf-8")
        return folder

    def a_market_to_decide(self) -> str:
        board = self.read(f"/api/board?day={PRACTICE}")
        return str(next(market["mic"] for market in board["markets"] if market["status"] not in ("closed", "not_due_yet")))

    def digest_of_draft(self, name: str = "Broker.md") -> str:
        return hashlib.sha256((self.root / "runs" / PRACTICE / "drafts" / name).read_bytes()).hexdigest()

    def draft_body(self, **change: object) -> dict[str, Any]:
        """A decision on Broker.md by the analyst, with the digest of the draft as it is now unless the test gives another."""
        body: dict[str, Any] = {"day": PRACTICE, "draft": "Broker.md", "decision": "approved", "by": ANALYST, "note": "", **change}
        return body if "sha256" in body else {**body, "sha256": self.digest_of_draft()}

    def board_digests(self) -> dict[str, Any]:
        """{mic: the digest of the market as the board gives it now}: what a person read when they say hold or trade."""
        return {market["mic"]: market.get("digest") for market in self.read(f"/api/board?day={PRACTICE}")["markets"]}

    def board_body(self, market: object, **change: object) -> dict[str, Any]:
        """Hold on a market by the trader, on the market's digest as the board gives it now unless the test gives another. A market the
        board does not have goes with the digest of one it has, which is an attacker's best guess."""
        body: dict[str, Any] = {"day": PRACTICE, "market": market, "decision": "hold", "by": TRADER, **change}
        if "digest" in body:
            return body
        digests = self.board_digests()
        known = digests.get(market) if isinstance(market, str) else None
        return {**body, "digest": known or next(iter(digests.values()), None)}

    def note_body(self, **change: object) -> dict[str, Any]:
        return {"day": PRACTICE, "about": {"kind": "market", "id": MARKET}, "text": "Seen.", "by": ANALYST, **change}

    def every_kind_of_change(self) -> tuple[httpx.Response, ...]:
        """One change of each kind a person makes, each rightly asked: the five answers."""
        market = self.a_market_to_decide()
        return (self.post("/api/drafts/decision", self.draft_body()), self.post("/api/board/decision", self.board_body(market)),
                self.post("/api/notes", self.note_body()), self.put("/api/desk", ZED),
                self.put("/api/settings", {"key": LIMIT, "value": 0.85, "by": ANALYST}))

    def an_explanation_to_confirm(self) -> tuple[str, str]:
        """The agent explained one finding away and the number check passed, so the explanation waits for a person: (item, digest), as
        the page reads them on the morning."""
        explained_by_the_agent(self.app)
        shown = self.read(f"/api/morning?day={PRACTICE}")["decide"]["explanations"][0]
        return shown["item_id"], shown["digest"]

    def limit(self, key: str = LIMIT) -> dict[str, Any]:
        return next(limit for limit in self.read("/api/controls")["limits"] if limit["key"] == key)

    def watching_records(self, on_write: Callable[[str], None]) -> AbstractContextManager[Any]:
        """os.replace, patched so that `on_write(name)` runs each time a record file is about to be put in place."""
        replace = os.replace

        def watched(source: str, target: str, **more: Any) -> None:  # noqa: ANN401 - os.replace's keywords
            name = self.named(str(target))
            if name in RECORD_FILES:
                on_write(name)
            replace(source, target, **more)

        return mock.patch.object(os, "replace", side_effect=watched)


def put_link(target: Path, place: Path) -> None:
    """Make `place` a link to `target`, in place of whatever the test's own copy held there."""
    if place.is_dir() and not place.is_symlink():
        shutil.rmtree(place)
    elif place.exists() or place.is_symlink():
        place.unlink()
    place.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(target, place)


def but_the_locks(names: list[str]) -> list[str]:
    """These files without the lock files of the records: a change may make one, and it is no record of anything."""
    return [name for name in names if not LOCK_FILE.fullmatch(name)]


@contextmanager
def desk_under_attack(source: Path, mode: str, tmp: Path, settings: Settings | None = None) -> Iterator[Attacked]:
    """The App in `mode` over `source`, a copy of the repo of the test's own that has had a run: the desk's deciders saved in the repo
    before the App opens (so a sandbox copy, and every copy made again, has them), then an execution trader and an engineer saved in the
    data. `settings` replaces the launch's own (its root and mode must be these)."""
    (source / "runs").mkdir(exist_ok=True)
    save_people(source)
    with desk_of(settings or Settings(root=source, mode=mode, port=PORT)) as desk:
        save_the_desk(desk.root)
        yield Attacked(desk.app, desk.client, source, tmp)

