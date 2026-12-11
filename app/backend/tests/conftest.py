"""The fixtures every test of the desk App shares: a throwaway copy of the repo, the App over it, and a client that asks it; the App
whose runner is the stand-in (tests/processes_support.py), as the tests of the processes it starts open it; and the programs a test starts
as a person starts the App, ended with the test.

The App is asked in-process through FastAPI's TestClient, as a page of its own address asks it; nothing is bound. The tests that need a
real server (tests/test_server.py) start one on port 0, or on a port the system gave the test. The join's own fixtures
(tests/join/conftest.py) run the capture once a run. Every copy of the repo lives in pytest's own temp folder, which is removed when the run
ends (`tmp_path_retention_policy = "none"`). Every run is judged by tests/ran.py: a test that is skipped, or expected to fail, fails the
session; tests/gates/test_ran.py proves it with pytest's own `pytester`."""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from desk_support import PORT, client_of
from fastapi import FastAPI
from fastapi.testclient import TestClient
from launch_support import Programs
from processes_support import Desk, desk_of
from server_support import copy_of_the_repo

from desk.core.context import DeskContext, open_context
from desk.main import create_app
from desk.settings import REAL, SANDBOX, Settings

pytest_plugins = ("ran", "pytester")


@pytest.fixture(scope="session")
def repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One copy of the repo in the workshop's start state for every test that only reads. The App in sandbox mode copies it again, so
    nothing a test does reaches this copy."""
    return copy_of_the_repo(tmp_path_factory.mktemp("shared") / "repo")


@pytest.fixture
def own_repo(tmp_path: Path) -> Path:
    """A copy of the repo for one test alone: real mode writes on it."""
    return copy_of_the_repo(tmp_path / "repo")


@pytest.fixture
def settings(repo: Path) -> Settings:
    return Settings(root=repo, mode=SANDBOX, port=PORT)


@pytest.fixture
def context(settings: Settings) -> Iterator[DeskContext]:
    """The App's context over a sandbox copy of the shared repo, stopped (and its copy removed) when the test ends."""
    opened = open_context(settings)
    yield opened
    opened.stop()


@pytest.fixture
def app(settings: Settings, context: DeskContext) -> FastAPI:
    return create_app(settings, context)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with client_of(app) as asking:
        yield asking


@pytest.fixture
def programs() -> Iterator[Programs]:
    """The programs a test starts as a person starts the App (tests/launch_support.py): each one still running when the test ends, however
    it ends, is stopped, so no App outlives its test."""
    held = Programs()
    yield held
    held.end()


@pytest.fixture
def real_settings(own_repo: Path) -> Settings:
    return Settings(root=own_repo, mode=REAL, port=PORT)


@pytest.fixture
def real_client(real_settings: Settings) -> Iterator[TestClient]:
    """The App in real mode on a copy of the repo of this test's own, which it opens and stops itself: what it writes lands in that copy."""
    with client_of(create_app(real_settings)) as asking:
        yield asking


@pytest.fixture(params=[SANDBOX, REAL])
def desk(request: pytest.FixtureRequest, settings: Settings, real_settings: Settings) -> Iterator[Desk]:
    """The App in each mode, its runner the stand-in: on the sandbox's copy, then on a repo of the test's own. A module whose App needs
    more (a guard that allows its lines, the desk's people saved) has a `desk` of its own."""
    with desk_of(settings if request.param == SANDBOX else real_settings) as opened:
        yield opened


@pytest.fixture
def sandbox(settings: Settings) -> Iterator[Desk]:
    """The App in the sandbox, its runner the stand-in: what it writes goes to its own copy of the shared repo."""
    with desk_of(settings) as opened:
        yield opened
