"""The page and the files of its bundle: the page is at `/` with this launch's token in one <meta name="app-token"> tag, a file of the
bundle is served at its own exact path, everything else is 404, and the page loads only from itself. A path that must give nothing is sent
byte for byte as it is written (tests/page/page_support.py `asked_as_written`), so a `..`, a `.` or a `//` reaches the App as a script
would send it."""
from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from desk_support import CANARY, PORT, client_of, refused, wall_headers_on
from fastapi.testclient import TestClient
from page.page_support import Markup, asked_as_written

from desk.core.context import open_context
from desk.main import create_app
from desk.settings import DIST, SANDBOX, Settings

PAGE_MARK = "THE-PAGE-ITSELF"
INDEX = f'<!doctype html><html><head><title>Desk</title></head><body><div id="root">{PAGE_MARK}</div></body></html>'
OLD_TOKEN = "a-token-of-an-earlier-launch"
SCRIPT = "console.log('desk');\n"


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    """Built screens of the test's own: a page, a script beside it, and a dot file that must never be served."""
    folder = tmp_path / "dist"
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text(INDEX, encoding="utf-8")
    (folder / "assets" / "index-abc.js").write_text(SCRIPT, encoding="utf-8")
    (folder / ".secret").write_text(CANARY, encoding="utf-8")
    return folder


def app_on(repo: Path, dist: Path) -> Iterator[tuple[TestClient, Settings]]:
    settings = Settings(root=repo, mode=SANDBOX, port=PORT, dist=dist)
    context = open_context(settings)
    try:
        with client_of(create_app(settings, context)) as asking:
            yield asking, settings
    finally:
        context.stop()


@pytest.fixture
def paged(repo: Path, dist: Path) -> Iterator[tuple[TestClient, Settings]]:
    yield from app_on(repo, dist)


def test_the_page_gets_the_token_and_the_bundle_is_served_at_its_own_paths_only(paged: tuple[TestClient, Settings]) -> None:
    client, settings = paged
    page = client.get("/")
    assert page.status_code == 200
    assert f'<meta name="app-token" content="{settings.token}">' in page.text
    assert page.headers["content-type"] == "text/html; charset=utf-8"
    script = client.get("/assets/index-abc.js")
    assert script.text == SCRIPT
    assert script.headers["content-type"] == "text/javascript; charset=utf-8"
    assert settings.token not in script.text


@pytest.mark.parametrize("path", ["/index.html", "/Index.html", "/INDEX.HTML", "/index.HTML", "/assets/../Index.html", "/.secret",
                                  "/assets/", "/assets/../index.html", "/assets/nope.js", "/app/backend/desk/main.py", "/agent.json",
                                  "/inputs/practice/borrow_check.csv", "/%2e%2e/agent.json", "/runs", "/config/people.json",
                                  "/assets/..%2findex.html", "/assets/%2e%2e/index.html", "/assets/index-abc.js%00.png",
                                  "/assets%5cindex-abc.js", "/assets/index-abc.js/", "/%s.js" % ("a" * 5000), "//assets/index-abc.js"])
def test_nothing_but_the_page_and_its_files_is_served(paged: tuple[TestClient, Settings], path: str) -> None:
    client, _ = paged
    answer = asked_as_written(client.app, path)
    assert answer.status_code == 404, path
    assert answer.text == "Not found.\n"
    assert PAGE_MARK not in answer.text
    assert CANARY not in answer.text
    wall_headers_on(answer)


def test_a_link_in_the_bundle_is_never_followed(paged: tuple[TestClient, Settings], dist: Path, tmp_path: Path) -> None:
    client, _ = paged
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text(CANARY, encoding="utf-8")
    os.symlink(outside / "secret.txt", dist / "assets" / "linked.js")
    os.symlink(outside, dist / "linked")
    for path in ("/assets/linked.js", "/linked/secret.txt"):
        answer = client.get(path)
        assert answer.status_code == 404, path
        assert CANARY not in answer.text


def test_the_page_is_asked_for_with_a_read_and_nothing_else(paged: tuple[TestClient, Settings]) -> None:
    client, settings = paged
    for method in ("POST", "PUT", "DELETE", "PATCH", "OPTIONS"):
        message = refused(client.request(method, "/", headers={"X-App-Token": settings.token}), 405, "method_not_allowed")
        assert message == f"This address does not answer to {method}."
    assert client.head("/").status_code == 200


@pytest.mark.parametrize(("what", "head"), [
    ("no tag in the file", ""),
    ("an empty tag", '<meta name="app-token" content="">'),
    ("a tag that holds the token of an earlier launch", f'<meta name="app-token" content="{OLD_TOKEN}">'),
    ("a tag in capitals with single quotes", f"<META NAME='app-token' CONTENT='{OLD_TOKEN}'>"),
    ("a tag that says its content before its name", f'<meta content="{OLD_TOKEN}" name="app-token">'),
    ("a tag with other attributes between the two", f'<meta name="app-token" id="t" content="{OLD_TOKEN}">'),
    ("two tags", f'<meta name="app-token" content="{OLD_TOKEN}"><meta content="{OLD_TOKEN}" name="app-token">')])
def test_the_token_is_in_the_page_in_one_tag_only_whatever_the_built_page_holds(repo: Path, dist: Path, what: str, head: str) -> None:
    (dist / "index.html").write_text(INDEX.replace("<head>", "<head>" + head), encoding="utf-8")
    for client, settings in app_on(repo, dist):
        page = client.get("/")
        tags = Markup(page.text).meta_named("app-token")
        assert [tag.get("content") for tag in tags] == [settings.token], what
        assert page.text.count(settings.token) == 1, what
        assert OLD_TOKEN not in page.text, what
        assert settings.token not in str(page.headers), what
        assert "set-cookie" not in page.headers


def test_a_page_of_the_bundle_never_goes_out_without_the_pages_rules(paged: tuple[TestClient, Settings], dist: Path) -> None:
    client, _ = paged
    for name in ("other.html", "assets/frame.html", "assets/picture.svg"):
        (dist / name).write_text(INDEX, encoding="utf-8")
        answer = client.get("/" + name)
        assert answer.status_code == 200, name
        rules = answer.headers["content-security-policy"]
        for rule in ("default-src 'self'", "script-src 'self'", "connect-src 'self'", "object-src 'none'", "form-action 'none'",
                     "frame-ancestors 'none'"):
            assert rule in rules, (name, rule)
        assert "unsafe-eval" not in rules


def test_without_built_screens_the_page_says_how_to_build_them_and_holds_no_token(repo: Path, tmp_path: Path) -> None:
    for client, settings in app_on(repo, tmp_path / "no_bundle"):
        page = client.get("/")
        assert page.status_code == 200
        assert "npm run build" in page.text
        assert "app/frontend" in page.text
        assert settings.token not in page.text
        assert Markup(page.text).meta_named("app-token") == []
        assert client.get("/assets/index.js").status_code == 404
        assert client.get("/api/meta").status_code == 200


def test_the_built_screens_are_the_codes_own_never_the_folder_it_is_started_from(repo: Path) -> None:
    settings = Settings(root=repo, mode=SANDBOX, port=PORT)
    assert settings.dist == DIST
    assert DIST.parts[-3:] == ("app", "frontend", "dist")
    assert repo not in settings.dist.parents
