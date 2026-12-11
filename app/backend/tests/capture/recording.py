"""The plumbing every morning of the capture shares: the App a morning runs on, the clock of the story, and the Recording that asks the App
and keeps each answer as one file.

A morning opens the App (desk.main.create_app) over a copy of the repo in a temp folder, in sandbox or real mode, with the tests' stand-in
runner, and asks it in-process through FastAPI's TestClient: nothing is bound. The copy is removed when the morning ends. One file is
one answer: {"method", "path", "status", "sent" (the body of a change), "answer"}, where the answer of a file to download is the list of
its JSON lines. Its name is `<moment>.<what>.json`, and it is written only after scrub() (capture/scrub.py) replaced what differs from one
launch to the next."""
from __future__ import annotations

import contextlib
import json
import shutil
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from unittest import mock

import httpx
import support
from desk_support import PORT, PRACTICE, client_of
from fastapi import FastAPI
from fastapi.testclient import TestClient
from premarket.core.timeutil import at_clock, parse_date
from premarket.schedule import schedule
from processes_support import ctrl_c_as_a_launch_has_it, save_people
from server_support import copy_of_the_repo
from stand_in import StandIn

from capture.scrub import Varies, held_secrets, of_this_machine, scrub
from desk.core.context import DeskApp, DeskContext, Options, open_context
from desk.main import create_app
from desk.settings import Settings

FILE = "borrow_check.csv"       # the file with the broker that has not answered: a blank cell
BY_DAY = ("version", "morning", "board", "overview", "feedback", "logs", "pipeline", "controls", "evals", "agents", "processes", "live")
NEED_A_RUN = ("board", "overview")      # the GETs of a day that answer 409 `no_run` before the checks have run
START = "/api/start"            # the places that are running: the App alone is the one place
READS = ("GET", "HEAD")         # what is asked without a token or a body
FEEDBACK_FILES = (("practice/broker_draft.json", json.dumps({"draft": "Broker.md", "said": "Name the broker's desk in the first line."})),
                  ("how_the_desk_writes.md", "# How the desk writes\n\nOne ask in each message.\n"))

AppOf = Callable[[Settings, DeskContext], FastAPI]
"""What makes the App over the context of a morning: desk.main.create_app, or a test's App made the same way."""
Kept = Callable[[str], None]
"""What is told the name of each answer as it is written."""


def ignore(name: str) -> None:
    """The Kept of a capture nobody watches."""


class CaptureError(Exception):
    """The capture cannot go on, in one sentence a person can act on."""


@dataclass(frozen=True)
class Wanted:
    """What the contract says the App answers to a request: the status, and the code when the answer is a refusal."""

    status: int = 200
    code: str = ""


SERVED = Wanted()


# ---- the App a morning runs on ------------------------------------------------------------------------------------------------------
def own_feedback(repo: Path) -> None:
    """feedback/ holds what the desk said of past drafts, and the capture never reads it: the copy gets two small files of the
    capture's own in its place, so the folder's listing is recorded and none of the desk's words are."""
    folder = repo / "feedback"
    shutil.rmtree(folder, ignore_errors=True)
    for name, text in FEEDBACK_FILES:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8")


class Morning:
    """One morning's App: a copy of the repo that has had a run folder made, whose people are the tests' deciders (save_people), whose
    feedback/ is the capture's own and that has no history/ (the copy never takes one), and the App over it in `mode`. Each launch is kept
    until the morning ends: the Terminal's moment starts the App again with another runner, as a person starts it again."""

    def __init__(self, mode: str, folder: Path, app_of: AppOf = create_app) -> None:
        self.mode, self.app_of = mode, app_of
        self.tmp = folder.resolve()
        self.source_repo = copy_of_the_repo(self.tmp / "repo")
        (self.source_repo / "runs").mkdir(exist_ok=True)      # a repo that has had a run: a fresh one has none
        save_people(self.source_repo)
        self.launches: list[tuple[DeskApp, TestClient]] = []

    def start(self, runner: StandIn | None = None) -> None:
        """Open the App over the copy, its processes started by the stand-in `runner` (the plain stand-in when None)."""
        own_feedback(self.source_repo)
        settings = Settings(root=self.source_repo, mode=self.mode, port=PORT)
        context = open_context(settings, Options(runner=runner or StandIn()))
        try:
            client = client_of(self.app_of(settings, context))
            client.__enter__()
        except BaseException:
            context.stop()
            raise
        self.launches.append((context, client))

    def stop(self) -> None:
        """Close every launch, the last first, and stop what each started."""
        while self.launches:
            context, client = self.launches.pop()
            try:
                client.__exit__(None, None, None)
            finally:
                context.stop()

    @property
    def context(self) -> DeskApp:
        """The context of the App that runs now."""
        return self.launches[-1][0]

    @property
    def repo(self) -> Path:
        """Where the data is: the copy the sandbox made, or the repo copy itself in real mode."""
        return Path(self.context.root)

    def api(self, method: str, path: str, body: object = None) -> httpx.Response:
        """Ask the App as the page does: a change carries this launch's token, as JSON."""
        headers = {} if method in READS else {"Content-Type": "application/json", "X-App-Token": self.context.token}
        content = None if body is None else json.dumps(body).encode("utf-8")
        return self.launches[-1][1].request(method, path, content=content, headers=headers)

    def get(self, path: str) -> httpx.Response:
        return self.api("GET", path)

    def read(self, path: str) -> Any:  # noqa: ANN401 - an answer is any JSON
        """The JSON of a GET that must answer 200: what a person reads off the App just before they press."""
        answer = self.get(path)
        if answer.status_code != 200:
            raise CaptureError(f"GET {path} answered {answer.status_code}, not 200: {answer.text[:300]}")
        return answer.json()

    def machine_paths(self) -> set[str]:
        """Every way the folders of this morning can be written down: the temp folder, the repo copy, and each launch's data folder and
        sandbox copy, as written and as resolved."""
        found = {str(self.tmp), str(self.source_repo), str(self.source_repo.resolve())}
        for context, _ in self.launches:
            found |= {str(context.root), str(Path(context.root).resolve())}
            if context.sandbox is not None:
                found |= {str(context.sandbox.folder), str(context.sandbox.given)}
        return found


@contextlib.contextmanager
def a_morning(mode: str, app_of: AppOf = create_app) -> Iterator[Morning]:
    """One morning's App, opened in a temp folder of its own, and closed with its copy removed however the morning ended. SIGINT is
    handled as `python3 -m desk` handles it, so what the App starts stops as Ctrl+C stops it."""
    with ctrl_c_as_a_launch_has_it(), tempfile.TemporaryDirectory(prefix="desk_capture_") as folder:
        morning = Morning(mode, Path(folder), app_of)
        try:
            morning.start()
            yield morning
        finally:
            morning.stop()


def story_moment(day: str = PRACTICE) -> datetime:
    """The moment the day's own morning is told at: its trading date and its clock."""
    context = json.loads((support.REPO_ROOT / "inputs" / day / "context" / "run_context.json").read_text(encoding="utf-8"))
    moment: datetime = at_clock(parse_date(context["trading_date"]), context["clock_utc"])
    return moment


@contextlib.contextmanager
def story_clock() -> Iterator[None]:
    """The schedule counts its next runs from the clock of the machine. While the capture runs it counts them from the story's own
    morning, so the next runs are the same in every capture."""
    count_from, moment = schedule.next_runs, story_moment()

    def from_the_story(config: schedule.Config, now: datetime, count: int = schedule.NEXT_RUNS) -> list[tuple[datetime, schedule.Job]]:
        del now  # the machine's clock, which the story's morning stands in for
        return count_from(config, moment, count)

    with mock.patch.object(schedule, "next_runs", from_the_story):
        yield


# ---- keeping an answer -------------------------------------------------------------------------------------------------------------
class Recording:
    """The answers of one morning's App, each kept as one file in a folder."""

    def __init__(self, case: Morning, folder: Path, began: datetime, on_kept: Kept = ignore) -> None:
        self.case, self.folder, self.began, self.on_kept = case, folder, began, on_kept
        self.paths: set[str] = set()
        self.names: list[str] = []
        self.leaks: list[str] = []
        self.not_served: list[str] = []

    def varies(self) -> Varies:
        """What differs in this launch, as it stands now: a sandbox that was made again has a folder of its own, and the folders it had
        before stay on the list."""
        self.paths |= self.case.machine_paths() | of_this_machine()
        return Varies(self.case.context.token, PORT, tuple(sorted(self.paths)), self.began)

    def get(self, name: str, path: str, status: int = 200) -> Any:  # noqa: ANN401 - an answer is any JSON
        return self.keep(name, "GET", path, None, status)

    def send(self, name: str, method: str, path: str, body: object, status: int = 200) -> Any:  # noqa: ANN401 - an answer is any JSON
        return self.keep(name, method, path, body, status)

    def when_served(self, name: str, method: str, path: str, body: object = None, wanted: Wanted = SERVED) -> Any:  # noqa: ANN401
        """keep() for what the contract names and the App may not do yet: an address, or a refusal with its code. While the App answers
        anything else nothing is written, and the request is kept on the list of what it does not serve."""
        answer = self.case.api(method, path, body)
        code = refusal_code(answer)
        if answer.status_code != wanted.status or (wanted.code and code != wanted.code):
            self.not_served.append(f"{method} {path} ({name}): answered {answer.status_code}{said_code(code)}, "
                                   f"not {wanted.status}{said_code(wanted.code)}")
            return None
        return self.kept(name, method, path, body, answer)

    def keep(self, name: str, method: str, path: str, body: object, status: int) -> Any:  # noqa: ANN401 - an answer is any JSON
        """Ask the App, hold it to the status this moment expects, write the answer down, and give the answer back as it came."""
        answer = self.case.api(method, path, body)
        if answer.status_code != status:
            raise CaptureError(f"{name}: {method} {path} answered {answer.status_code}, not {status}: {answer.text[:300]}")
        return self.kept(name, method, path, body, answer)

    def kept(self, name: str, method: str, path: str, body: object, answer: httpx.Response) -> Any:  # noqa: ANN401 - any JSON
        """Write an answer down under its name, and give it back as it came."""
        varies = self.varies()
        if any(form in answer.text for form in varies.paths):
            self.leaks.append(f"{name} ({method} {path})")
        record: dict[str, Any] = {"method": method, "path": path, "status": answer.status_code}
        if body is not None:
            record["sent"] = body
        self.write(name, {**record, "answer": as_json(answer)}, varies)
        return as_json(answer)

    def write(self, name: str, record: dict[str, Any], varies: Varies) -> None:
        if name in self.names:
            raise CaptureError(f"Two answers are called {name}. Each needs a name of its own.")
        text = json.dumps(scrub(record, varies), indent=1, ensure_ascii=False) + "\n"
        if held_secrets(text, varies):
            raise CaptureError(f"{name} still holds the token or a folder of this machine after the scrub, so it was not written.")
        (self.folder / f"{name}.json").write_text(text, encoding="utf-8")
        self.names.append(name)
        self.on_kept(name)


def as_json(answer: httpx.Response) -> Any:  # noqa: ANN401 - an answer is any JSON
    """The answer as JSON. A file to download (GET /logs/export: JSON lines, as an attachment) is the list of its lines, each read as
    JSON, in the order it has them."""
    if "attachment" in answer.headers.get("content-disposition", ""):
        return [json.loads(line) for line in answer.text.splitlines() if line.strip()]
    return answer.json()


def refusal_code(answer: httpx.Response) -> str | None:
    """The code of a refusal, or None for an answer that is not one."""
    body = as_json(answer)
    error = body.get("error") if isinstance(body, dict) else None
    code = error.get("code") if isinstance(error, dict) else None
    return code if isinstance(code, str) else None


def said_code(code: str | None) -> str:
    return f" `{code}`" if code else ""


def every_get(m: Recording, moment: str, board: int = 200) -> None:
    """Every GET the screens make for a day, kept under one moment's name: the page asks where it may start each time it opens, and
    then for the day (with the processes the App started, which every screen shows), the Run screen for the scheduler, which is the
    root's and of no day, and the Logs screen for the first page of the history, and its second page (`history-page-2`) when it has
    more than one. The live log is kept as the page reads it: its first read, and the read that goes on from its cursor (`live-next`).
    The logs are kept in both orders of their timeline: the Logs screen and the Board's logs show the newest first.
    `board` is what the board and the overview answer: 409 while the checks have not run."""
    m.get(f"{moment}.meta", "/api/meta")
    m.when_served(f"{moment}.start", "GET", START)
    read = {name: m.get(f"{moment}.{name}", f"/api/{name}?day={PRACTICE}", board if name in NEED_A_RUN else 200) for name in BY_DAY}
    live = read["live"]
    if isinstance(live, dict) and isinstance(live.get("cursor"), str):
        m.get(f"{moment}.live-next", f"/api/live?day={PRACTICE}&after={live['cursor']}")      # the read the page goes on with
    m.get(f"{moment}.logs-newest", f"/api/logs?day={PRACTICE}&order=newest")
    m.get(f"{moment}.scheduler", "/api/scheduler")
    history = m.get(f"{moment}.history", f"/api/history?day={PRACTICE}&page=1")
    if isinstance(history, dict) and isinstance(history.get("pages"), int) and history["pages"] > 1:
        m.get(f"{moment}.history-page-2", f"/api/history?day={PRACTICE}&page=2")      # the next page the Logs screen asks for
    m.get(f"{moment}.file", f"/api/days/{PRACTICE}/file?path={FILE}")
