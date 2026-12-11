"""Helpers the tests of the desk App share: how a test asks the App, and how it looks at the files after. The day, the days that are not
one, the log and the looks at a folder are here too."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import Any
from unittest import mock

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

PORT = 8811                      # the port the App says it is on, in a test that binds nothing
PRACTICE = "practice"
UTC_STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")      # a time as the engine writes it
DESK_LOG = "runs/desk.log.jsonl"
SAVED_RUN = Path(__file__).resolve().parents[3] / "docs" / "example-runs" / PRACTICE      # the saved run of the practice morning
LOCKS = ".locks"                 # the lock files of the records (premarket/core/recording.py): they hold no data, only a lock
AS_ROOT = ("These tests make a file or a folder unreadable with mode 000, and the owner of a file reads it whatever its mode: run as root "
           "they would prove nothing. Run them as an ordinary user.")
OWN = f"127.0.0.1:{PORT}"
WALL_HEADERS = {"cache-control": "no-store", "x-content-type-options": "nosniff", "x-frame-options": "DENY",
                "referrer-policy": "no-referrer"}
NEVER_SENT = ("set-cookie", "location", "refresh", "link")
JSON = "application/json; charset=utf-8"
CANARY = "SECRET-CANARY-5d1c"
LIMIT = "borrow.min_approval_ratio"      # the limit a test changes


def client_of(app: FastAPI, port: int = PORT) -> TestClient:
    """A client that asks the App as a page of its own address does, the App being on `port`. A bug that escapes the App fails the test
    that met it."""
    return TestClient(app, base_url=f"http://127.0.0.1:{port}")


def error_of(answer: httpx.Response) -> dict[str, str]:
    """The refusal of an answer: its `error`, after checking that the answer is the refusal shape and nothing else."""
    body = answer.json()
    assert sorted(body) == ["error"], body
    assert sorted(body["error"]) == ["code", "message"], body
    return body["error"]


def done(answer: httpx.Response) -> Any:  # noqa: ANN401 - an answer's JSON
    """The JSON of an answer that must have worked: a change or a read a test depends on is never left unchecked."""
    assert answer.status_code == 200, answer.text[:300]
    return answer.json()


def read(client: TestClient, path: str) -> Any:  # noqa: ANN401 - an answer's JSON
    """GET a path that must answer 200, and its JSON."""
    return done(client.get(path))


def refused(answer: httpx.Response, status: int, code: str) -> str:
    """Check that an answer is this refusal, sent as JSON, and give its message."""
    assert answer.status_code == status, (answer.status_code, answer.text[:300])
    assert answer.headers["content-type"] == JSON, answer.headers
    error = error_of(answer)
    assert error["code"] == code, error
    return error["message"]


def not_a_day(*more: object) -> list[tuple[object, int, str]]:
    """The days every endpoint of a day refuses, each (day, status, code): a name the inputs have no folder for (404 `day_not_found`),
    a name that is a path (400 `bad_name`), then each of `more`, another name that is not one (400 `bad_name`)."""
    return [("nope", 404, "day_not_found"), ("../x", 400, "bad_name"), *((day, 400, "bad_name") for day in more)]


def wall_headers_on(answer: httpx.Response) -> None:
    """The wall's headers are on the answer, and nothing that sets or points the browser anywhere is."""
    for name, value in WALL_HEADERS.items():
        assert answer.headers.get(name) == value, (name, answer.status_code, answer.headers)
    assert "frame-ancestors 'none'" in answer.headers.get("content-security-policy", ""), answer.headers
    for name in NEVER_SENT:
        assert name not in answer.headers, (name, answer.headers)
    assert not [name for name in answer.headers if name.lower().startswith("access-control-")], answer.headers


def files_of(folder: Path) -> dict[str, bytes]:
    """{path from the folder: bytes} of every file under it, the lock files of the records left out (they hold no data)."""
    found = {}
    for here, folders, names in os.walk(folder):
        folders[:] = [name for name in folders if name != LOCKS]
        for name in names:
            path = Path(here) / name
            found[path.relative_to(folder).as_posix()] = path.read_bytes()
    return found


def changed_between(before: dict[str, bytes], after: dict[str, bytes]) -> list[str]:
    """The files that are new, gone or different."""
    return sorted(path for path in set(before) | set(after) if before.get(path) != after.get(path))


def desk_log(root: Path) -> list[dict[str, Any]]:
    """The lines of the desk log under a data folder, each read as JSON: none when there is no log yet."""
    log = root / DESK_LOG
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def strings_in(value: object) -> Iterator[str]:
    """Every text inside a JSON document, the names of its fields too: as it was read, whatever escapes the file wrote it with."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from strings_in(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings_in(item)


def tree(root: Path) -> dict[str, str]:
    """{path from the folder: sha256} of every file under it: the bytes only, no times."""
    return {path: hashlib.sha256(data).hexdigest() for path, data in files_of(root).items()}


def digest_of(path: Path) -> str:
    """The sha256 of a file, as the page sends it back with a decision."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stat_and_digest(path: str) -> tuple[int, int, str] | None:
    """(size, mtime_ns, sha256) of one file, or None when it cannot be read now."""
    try:
        info = os.stat(path)
        with open(path, "rb") as handle:
            return info.st_size, info.st_mtime_ns, hashlib.sha256(handle.read()).hexdigest()
    except OSError:
        return None


def files_under(root: Path) -> Iterator[str]:
    """The path of every file under a folder, folder by folder in name order. The lock files of the records are left out: they hold
    nothing, and a change that is refused still takes the lock to read the record."""
    for here, subfolders, files in os.walk(str(root)):
        subfolders[:] = sorted(name for name in subfolders if name != LOCKS)
        for name in sorted(files):
            yield os.path.join(here, name)


def snapshot(*roots: Path) -> dict[str, tuple[int, int, str]]:
    """{path: (size, mtime_ns, sha256)} of every file under these folders: what a later look compares with to say nothing was written."""
    found = {path: stat_and_digest(path) for root in roots for path in files_under(root)}
    return {path: held for path, held in found.items() if held is not None}


def refuse_to_run_as_root() -> None:
    """Fail, never skip, a test that makes a file or a folder unreadable: a mode of 000 stops nobody who is root, so a green run would say
    nothing."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        raise AssertionError(AS_ROOT)


def folders_made() -> tuple[list[str], AbstractContextManager[Callable[..., str]]]:
    """(the folders `tempfile.mkdtemp` makes while the patch is on, the patch): kept, so that a test can say that none is left."""
    made: list[str] = []
    real = tempfile.mkdtemp

    def making(*args: Any, **named: Any) -> str:  # noqa: ANN401 - mkdtemp's own arguments, passed on
        made.append(real(*args, **named))
        return made[-1]

    return made, mock.patch("tempfile.mkdtemp", making)


@contextmanager
def locked(path: Path, mode: int = 0o000) -> Iterator[Path]:
    """A file or a folder at `mode` while the block runs, and at its own mode again after, so that its folder can be removed. Fails, never
    skips, as root: the owner of a file reads it whatever its mode, so a green run would prove nothing."""
    refuse_to_run_as_root()
    own = path.stat().st_mode & 0o777
    path.chmod(mode)
    try:
        yield path
    finally:
        path.chmod(own)
