"""The built page as the App serves it: the committed bundle in app/frontend/dist, asked in-process through the App's own wall.

What is held: this launch's token is in the page's <meta name="app-token"> tag and nowhere else (no file of the bundle as it is served, no
answer the screens read); the page carries the App's own policy (desk/core/wall.py) and runs no text of its own; every file of the bundle
is served at its own path with its type and its bytes, and every file a page or a chunk names is there; no built file names another host
but the known ones; each screen of the one list (app/frontend/src/app/screens.ts) is a chunk of its own, loaded when it is opened, and
React is a chunk apart; a path outside the bundle gives nothing; and the browser keeps no answer.

The App's own policy is Practice's without inline style, and it goes out with every answer, not with the page alone; the test says both
are on purpose.
In this bundle a screen's chunk is named after the module its code is in (TodayScreen-<hash>.js), React 19's errors point at react.dev,
and React Router, in the entry chunk, holds two addresses of its own. Each is on the list of known addresses with its reason, and an
address is known only when it is on the list exactly.

Not held here: that the committed bundle is the one the source builds. That needs Node and a production build, which the gate "The built
page" runs. What tests/page/test_page.py holds over a bundle of its own (the token in no header, the not-found page, /assets/, /index.html
and a missing file of assets/) is not held twice. The places to start from (/api/start) are held by tests/test_start.py.

A bundle that is not built is a failure with the command that builds it, never a skipped test. No test here builds or writes anything."""
from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
from capture.recording import BY_DAY, NEED_A_RUN, START
from desk_support import PRACTICE
from fastapi import FastAPI
from fastapi.testclient import TestClient
from page.page_support import Markup, Tag, asked_as_written
from premarket.practice import static

from desk.core.wall import CSP
from desk.settings import DIST, Settings

Files = dict[str, bytes]
"""{path inside the bundle: bytes} of every file of a bundle."""

SCREENS_LIST = DIST.parent / "src" / "app" / "screens.ts"       # the one list of the screens: the bar and the router are built from it
BUILD = "cd app/frontend && npm install && npm run build"
NOT_BUILT = f"The App's screens are not built: app/frontend/dist/index.html is missing. Build them:\n    {BUILD}"
NOT_FOUND = "Not found.\n"
NOT_KEPT = "no-store"                    # Cache-Control: the browser keeps no answer, so a page never shows a morning that is over
TEXT = (".html", ".js", ".mjs", ".css", ".svg", ".json", ".txt", ".webmanifest")
REACT = re.compile(r"Symbol\.for\(([\"'`])react\.(?:transitional\.)?element\1\)")    # what React's own code holds, however it is quoted
# An address a built file may hold, with the reason. Each is a name or a sentence: the page fetches none of them.
KNOWN_ADDRESSES = {
    "http://www.w3.org/2000/svg": "the SVG namespace: React's DOM code, the icon in the page's own head, and the pictures in its styles",
    "http://www.w3.org/1999/xlink": "an XML namespace in React's DOM code",
    "http://www.w3.org/XML/1998/namespace": "an XML namespace in React's DOM code",
    "http://www.w3.org/1998/Math/MathML": "the MathML namespace in React's DOM code",
    "https://react.dev/errors/": "the start of the address in the text of React's own errors: a person may open it, the page never does",
    "https://reactrouter.com/en/main/routers/picking-a-router": "the address in the text of one of React Router's errors: a person may "
                                                                "open it, the page never does",
    "http://localhost": "the base React Router reads a path against when a page has no address of its own: a name, never asked",
}
# A bundle quotes a text with ", ' or `, and may write a slash as \/.
ADDRESS = re.compile(r"(?:https?|wss?|ftp):\\?/\\?/(?:[^\s\"'`<>)\\]|\\/)+")
NAMED_FILE = re.compile(r"""["'`(]((?:\.{1,2}/|assets/)[\w./@-]+\.(?:js|mjs|css|svg|png|jpg|gif|webp|ico|woff2?|ttf|json|webmanifest))"""
                        r"""["'`)]""")
LOADED_LATER = re.compile(r"""\bimport\(\s*["'`]\./([^"'`]+)["'`]\s*\)""")
LOADED_AT_ONCE = re.compile(r"""(?:\bfrom|\bimport)\s*["'`]\./([^"'`]+\.js)["'`]""")
SCREEN_ID = re.compile(r"\bid:\s*'(\w+)'")
# One screen of the list: its id, then the module its code is in, before the next id.
SCREEN_ENTRY = re.compile(r"""\bid:\s*'(\w+)'(?:(?!\bid:).)*?\bimport\(\s*'[^']*/(\w+)'\s*\)""", re.DOTALL)
# Paths that try to leave the bundle, as a browser or a script could spell them. None may give a file.
OUT_OF_THE_BUNDLE = ("/assets/../../../../agent.json", "/assets/..%2f..%2f..%2f..%2fagent.json", "/assets/%2e%2e/%2e%2e/%2e%2e/agent.json",
                     "/assets/..%5c..%5cagent.json", "/..%2f..%2fagent.json", "/assets//etc/passwd", "/assets/%00/x.js",
                     "/assets/../index.html", "/assets/../../__init__.py", "/assets/..%2f..%2f__init__.py", "/.%2e/app.py")


def built_files(dist: Path) -> Files:
    """{path inside the bundle: bytes} of every file of the built screens."""
    return {path.relative_to(dist).as_posix(): path.read_bytes() for path in sorted(dist.rglob("*")) if path.is_file()}


def texts(files: Files) -> dict[str, str]:
    """{path: text} of the files of a bundle that are text."""
    return {name: raw.decode("utf-8") for name, raw in files.items() if Path(name).suffix.lower() in TEXT}


def addresses(text: str) -> list[str]:
    """Every address of another host a text holds, as it is written, without the full stop of a sentence it ends."""
    return [found.replace("\\/", "/").removesuffix(".") for found in ADDRESS.findall(text)]


def unknown_addresses(files: Files) -> list[str]:
    """The addresses in a bundle that are not on the list of known ones, exactly: "file: address"."""
    return sorted(f"{name}: {address}" for name, text in texts(files).items() for address in addresses(text)
                  if address not in KNOWN_ADDRESSES)


def named_files(name: str, text: str) -> set[tuple[str, str]]:
    """The files of the bundle a text names, each as (path inside the bundle, as written). A chunk names its neighbours from its own folder;
    the list a chunk loads ahead of time names them from the page's folder."""
    folder = Path(name).parent
    return {(os.path.normpath((folder / found).as_posix()), found) for found in NAMED_FILE.findall(text)}


def dangling(files: Files) -> list[str]:
    """The files a page or a chunk names that are not in the bundle, from its own folder or from the page's: "file names path"."""
    return sorted(f"{name} names {written}" for name, text in texts(files).items() for resolved, written in named_files(name, text)
                  if resolved not in files and os.path.normpath(written) not in files)


def page_tags(files: Files) -> list[Tag]:
    """The tags of the bundle's page, as the file holds them."""
    return Markup(files["index.html"].decode("utf-8")).tags


def fetched_at_once(tags: list[Tag]) -> list[str]:
    """What a page's tags tell a browser to fetch at once, as written: its script, its styles and every chunk it loads ahead."""
    return [attributes.get("src") or attributes.get("href") or "" for tag, attributes in tags
            if tag == "script" or (tag == "link" and attributes.get("rel") in ("stylesheet", "modulepreload"))]


def named_by_the_page(files: Files) -> list[str]:
    """The files the page's own head tells a browser to fetch at once, each as a path inside the bundle."""
    return [os.path.normpath(written) for written in fetched_at_once(page_tags(files))]


def entry_of(files: Files) -> str:
    """The chunk the page starts with: the one its <script type="module"> names."""
    scripts = [attributes.get("src") or "" for tag, attributes in page_tags(files) if tag == "script"]
    return os.path.normpath(scripts[0]) if scripts else ""


def loaded_at_once(files: Files, start: list[str]) -> set[str]:
    """The files a browser fetches before the page can show anything: what the page's head names, every chunk those import, and they
    import."""
    seen: set[str] = set()
    waiting = list(start)
    while waiting:
        name = waiting.pop()
        if name in seen or name not in files:
            continue
        seen.add(name)
        waiting += [os.path.normpath((Path(name).parent / found).as_posix())
                    for found in LOADED_AT_ONCE.findall(files[name].decode("utf-8"))]
    return seen


def loaded_later(files: Files) -> set[str]:
    """The chunks some chunk loads only when it needs them: a dynamic import of a file beside it."""
    return {os.path.normpath((Path(name).parent / found).as_posix())
            for name, text in texts(files).items() if name.endswith(".js") for found in LOADED_LATER.findall(text)}


def screens_in(name: str, screens: dict[str, str]) -> list[str]:
    """The screens a file of the bundle is named after, by the whole name before its hash (which may hold a dash too):
    `TodayScreen-DMuHKUeY.js` and `TodayScreen-_9LcsanJ.css` are Today's; `EmptyOr-xTodayScreen.js`, whose hash holds a screen's
    module, and `TodayScreenParts-x.js`, a longer name, are no screen's."""
    file = Path(name).name.lower()
    return [screen for screen, module in screens.items() if file.startswith(f"{module.lower()}-")]


def chunks_of(screen: str, later: set[str], screens: dict[str, str]) -> list[str]:
    """The chunks named after a screen among the ones some chunk loads only when it needs them."""
    return sorted(name for name in later if name.endswith(".js") and screen in screens_in(name, screens))


@pytest.fixture(scope="module", autouse=True)
def bundle() -> Files:
    """The committed bundle, read once for the file. Without one, every test here fails with the command that builds it."""
    if not (DIST / "index.html").is_file():
        pytest.fail(NOT_BUILT, pytrace=False)
    return built_files(DIST)


@pytest.fixture(scope="module")
def screens() -> dict[str, str]:
    """{screen: the module its code is in}, read from the one list of the screens. Every screen the list names is read, or the test
    fails."""
    source = SCREENS_LIST.read_text(encoding="utf-8")
    found = dict(SCREEN_ENTRY.findall(source))
    assert found, f"No screen was read from {SCREENS_LIST.name}."
    assert list(found) == SCREEN_ID.findall(source), f"A screen of {SCREENS_LIST.name} names no module its code is in: {found}"
    return found


# ---- the token is in one place ---------------------------------------------------------------------------------------------------------
def test_the_page_carries_this_launchs_token_in_its_meta_tag_and_nowhere_else(client: TestClient, settings: Settings) -> None:
    """The committed page as served. tests/page/test_page.py holds the same over pages of its own, and that no header holds the token."""
    page = client.get("/")
    tags = Markup(page.text).meta_named("app-token")
    assert [tag.get("content") for tag in tags] == [settings.token]
    assert page.text.count(settings.token) == 1


def test_the_file_on_disk_holds_an_empty_tag_and_no_token(bundle: Files) -> None:
    """The token is put in when the page is served: the committed file has the tag, empty."""
    tags = [attributes for tag, attributes in page_tags(bundle) if tag == "meta" and attributes.get("name") == "app-token"]
    assert [tag.get("content") for tag in tags] == [""]


def test_no_file_of_the_bundle_as_it_is_served_holds_the_token(client: TestClient, settings: Settings, bundle: Files) -> None:
    """Only the page gets the token: a chunk, a style or a picture never does."""
    token = settings.token.encode("utf-8")
    holding = [name for name in bundle if name != "index.html" and token in client.get("/" + name).content]
    assert holding == []


def test_no_answer_the_screens_read_holds_the_token(client: TestClient, settings: Settings) -> None:
    """Each read is pinned to its status, so that none passes for not being found: before a run, the board and the overview answer 409."""
    wanted = {"/api/meta": 200, START: 200} | {f"/api/{name}?day={PRACTICE}": 409 if name in NEED_A_RUN else 200 for name in BY_DAY}
    answers = {path: client.get(path) for path in wanted}
    assert {path: answer.status_code for path, answer in answers.items()} == wanted
    assert [path for path, answer in answers.items() if settings.token in answer.text] == []


# ---- the page runs no text of its own --------------------------------------------------------------------------------------------------
def test_the_page_carries_the_apps_own_policy_word_for_word(client: TestClient, bundle: Files) -> None:
    """Two choices of the App's own, on purpose. It sends its own policy (desk.core.wall.CSP): Practice's shared one without
    'unsafe-inline' for styles, because the page has no inline style. And the policy goes out with every answer, so a file of the bundle,
    an answer and a refusal carry it word for word too, not the page alone."""
    for path in ("/", "/" + entry_of(bundle), "/api/meta", "/no-such-file"):
        answer = client.get(path)
        assert answer.headers["content-security-policy"] == CSP, path
        assert answer.headers["x-frame-options"] == "DENY", path


def test_the_policy_lets_no_script_run_that_is_not_a_file_of_the_page(client: TestClient) -> None:
    """Read from the policy as it is sent, not from the shared text."""
    policy = client.get("/").headers["content-security-policy"]
    assert [part.strip() for part in policy.split(";") if part.strip().startswith("script-src")] == ["script-src 'self'"]
    assert "unsafe-eval" not in policy


def test_the_built_page_has_no_script_or_style_written_into_it(bundle: Files) -> None:
    """The policy lets no inline script run: the page has none to need it."""
    markup = Markup(bundle["index.html"].decode("utf-8"))
    assert markup.inline == []
    assert [tag for tag, _ in markup.tags if tag == "style"] == []
    assert [attributes for tag, attributes in markup.tags if tag == "script" and not attributes.get("src")] == []


def test_no_tag_of_the_built_page_has_an_attribute_that_runs_code(bundle: Files) -> None:
    """No handler such as onclick, and no link that is a script."""
    tags = page_tags(bundle)
    handlers = [f"<{tag} {name}>" for tag, attributes in tags for name in attributes if name.lower().startswith("on")]
    scripts_as_links = [f"<{tag} {name}>" for tag, attributes in tags for name, value in attributes.items()
                        if (value or "").strip().lower().startswith("javascript:")]
    assert handlers + scripts_as_links == []


def test_the_page_as_it_is_served_is_the_file_with_the_token_filled_in_and_nothing_added(client: TestClient, settings: Settings,
                                                                                            bundle: Files) -> None:
    """The App fills the token in with the engine's own code (static.with_token), and adds nothing."""
    assert client.get("/").text == static.with_token(bundle["index.html"].decode("utf-8"), settings.token)


# ---- every file of the bundle is served ------------------------------------------------------------------------------------------------
def test_each_file_is_served_at_its_own_path_with_its_type_and_its_bytes(client: TestClient, bundle: Files) -> None:
    """Every file but the page, which is served at / alone."""
    files = {name: raw for name, raw in bundle.items() if name != "index.html"}
    assert files, "The bundle holds the page and nothing else."
    for name, raw in files.items():
        answer = client.get("/" + name)
        assert answer.status_code == 200, name
        assert answer.headers["content-type"] == static.TYPES[Path(name).suffix.lower()], name
        assert answer.content == raw, name


def test_every_file_of_the_bundle_has_a_type_the_server_knows(bundle: Files) -> None:
    """A file of a type the server does not know would go out as bytes of no type."""
    assert [name for name in bundle if Path(name).suffix.lower() not in static.TYPES] == []


def test_a_browser_is_told_not_to_guess_a_type(client: TestClient, bundle: Files) -> None:
    """The page, an answer and every file of the bundle."""
    for path in ["/", "/api/meta"] + ["/" + name for name in bundle if name != "index.html"]:
        assert client.get(path).headers["x-content-type-options"] == "nosniff", path


def test_every_file_the_page_or_a_chunk_names_is_in_the_bundle(bundle: Files) -> None:
    """A chunk names its neighbours from its own folder, and the list it loads ahead from the page's: each is there."""
    assert dangling(bundle) == []


def test_the_page_names_its_script_and_its_styles_from_its_own_folder(client: TestClient) -> None:
    """The page as served, so that it works at any address it is opened from."""
    named = fetched_at_once(Markup(client.get("/").text).tags)
    assert named, "The page names no script and no style."
    assert [path for path in named if not path.startswith("./assets/")] == []


# ---- nothing names another host --------------------------------------------------------------------------------------------------------
def test_no_built_file_holds_an_address_that_is_not_on_the_list_of_known_ones(bundle: Files) -> None:
    """The list is matched exactly, never by the start of an address: http://localhost:8765/... is not known."""
    assert unknown_addresses(bundle) == [], ("A built file names another host. If the page never asks it, add the address to "
                                             "KNOWN_ADDRESSES with the reason; if it does, take it out of the screens.")


def test_every_known_address_is_still_in_the_bundle(bundle: Files) -> None:
    """The list says what the bundle holds, and no more."""
    held = {address for text in texts(bundle).values() for address in addresses(text)}
    gone = [known for known in KNOWN_ADDRESSES if known not in held]
    assert gone == [], "An address on the list is no longer in the bundle: take it off the list."


def test_an_address_is_found_however_a_built_file_writes_it() -> None:
    """In double quotes, back quotes and with escaped slashes; at the end of a sentence; and with a port, which no known address has."""
    written = 'a="https://example.com/x.js";b=`wss://example.org`;c="http:\\/\\/example.net\\/y";d=`See https://example.com/z.`'
    assert addresses(written) == ["https://example.com/x.js", "wss://example.org", "http://example.net/y", "https://example.com/z"]
    files = {"a.js": b'fetch("https://example.com/x")', "b.js": b'n="http://www.w3.org/2000/svg"', "c.png": b"https://example.com",
             "d.js": b"u=`http://localhost:8765/api/session`", "e.js": b"r=`http://localhost`"}
    assert unknown_addresses(files) == ["a.js: https://example.com/x", "d.js: http://localhost:8765/api/session"]


def test_the_policy_lets_the_page_ask_only_itself(client: TestClient) -> None:
    """Read from the policy as it is sent, not from the shared text."""
    policy = client.get("/").headers["content-security-policy"]
    for part in ("default-src 'self'", "connect-src 'self'", "object-src 'none'", "base-uri 'none'", "form-action 'none'"):
        assert part in policy
    assert addresses(policy) == []


# ---- each screen is its own chunk ------------------------------------------------------------------------------------------------------
def test_the_page_starts_with_one_chunk_of_the_bundle(bundle: Files) -> None:
    """The page's one script is a file of assets/."""
    entry = entry_of(bundle)
    assert entry in bundle
    assert entry.startswith("assets/"), entry


def test_each_screen_is_a_chunk_that_is_loaded_when_it_is_opened(bundle: Files, screens: dict[str, str]) -> None:
    """Every screen of the one list, each with a chunk of its own, and never a list of the test's own."""
    chunks = {screen: chunks_of(screen, loaded_later(bundle), screens) for screen in screens}
    assert {screen: len(found) for screen, found in chunks.items()} == dict.fromkeys(screens, 1), chunks
    assert len({found[0] for found in chunks.values()}) == len(screens)


def test_no_screen_and_no_screens_styles_are_loaded_before_the_screen_is_opened(bundle: Files, screens: dict[str, str]) -> None:
    """What the page's head names, and what those import, holds no screen's chunk and no screen's styles."""
    early = sorted(name for name in loaded_at_once(bundle, named_by_the_page(bundle)) if screens_in(name, screens))
    assert early == [], "The page fetches a screen before anybody opens it: its head or its first chunk names these."


def test_react_is_in_one_chunk_apart_from_the_entry_and_from_every_screen(bundle: Files, screens: dict[str, str]) -> None:
    """React's own code, by the element marker it holds (React 19 has two), in one chunk the page loads ahead."""
    holding = [name for name, text in texts(bundle).items() if REACT.search(text)]
    assert len(holding) == 1, f"React's code is in {holding or 'no chunk'}."
    assert holding[0] != entry_of(bundle), "React is built into the entry chunk: give it a vendor chunk of its own."
    later = loaded_later(bundle)
    assert [screen for screen in screens if holding[0] in chunks_of(screen, later, screens)] == []
    assert holding[0] in loaded_at_once(bundle, named_by_the_page(bundle))


def test_the_chunks_are_told_apart_the_way_a_bundle_writes_them() -> None:
    """The helpers above, over a bundle of six files: quotes of each kind, and the list of files a chunk loads ahead of a screen."""
    files = {"index.html": b'<script type="module" src="./assets/index-a.js"></script><link rel="stylesheet" href="./assets/index-s.css">',
             "assets/index-a.js": b'import{r}from"./vendor-b.js";const m=()=>import("./BoardScreen-c.js"),'
                                  b"l=()=>import(`./LogsScreen-d.js`);",
             "assets/vendor-b.js": b"export const r=1;", "assets/BoardScreen-c.js": b'import{r}from"./vendor-b.js";',
             "assets/LogsScreen-d.js": b"import{r}from`./vendor-b.js`;", "assets/index-s.css": b"a{}"}
    assert entry_of(files) == "assets/index-a.js"
    assert named_by_the_page(files) == ["assets/index-a.js", "assets/index-s.css"]
    assert loaded_at_once(files, named_by_the_page(files)) == {"assets/index-a.js", "assets/vendor-b.js", "assets/index-s.css"}
    assert loaded_later(files) == {"assets/BoardScreen-c.js", "assets/LogsScreen-d.js"}
    assert dangling(files) == []
    assert dangling({**files, "assets/x.js": b'import("./gone-d.js")'}) == ["assets/x.js names ./gone-d.js"]
    assert dangling({**files, "assets/y.js": b'm.f=["./BoardScreen-c.js","./gone-e.css"]'}) == ["assets/y.js names ./gone-e.css"]


def test_a_file_is_a_screens_by_its_name_and_never_by_its_hash(screens: dict[str, str]) -> None:
    """Over the names the one list gives: a hash may hold a dash, or a screen's module, and a longer name is another module's."""
    assert screens_in("assets/TodayScreen-DMuHKUeY.js", screens) == ["today"]
    assert screens_in("assets/TodayScreen-_9LcsanJ.css", screens) == ["today"]
    assert screens_in("assets/RunScreen-Cll0-jtt.js", screens) == ["run"]
    assert screens_in("assets/EmptyOr-xTodayScreen.js", screens) == []
    assert screens_in("assets/TodayScreenParts-x.js", screens) == []


# ---- nothing outside the bundle is served ----------------------------------------------------------------------------------------------
def test_a_file_that_is_not_in_the_bundle_is_not_found_and_is_not_the_page(client: TestClient) -> None:
    """The paths tests/page/test_page.py does not hold: the folder of the chunks, a screen's name, and a file in no folder of the bundle.
    The answer is pinned to the App's own words, which hold no token and no page."""
    for path in ("/assets", "/favicon.ico", "/markets", "/assets/sub/x.css"):
        answer = client.get(path)
        assert (answer.status_code, answer.text) == (404, NOT_FOUND), path


def test_a_path_is_sent_to_the_app_as_it_is_written(app: FastAPI, client: TestClient, bundle: Files) -> None:
    """Why the paths below are sent as written: the test client takes the `.` out and gets the chunk, while the App refuses the path as
    it was sent."""
    path = "/assets/./" + Path(entry_of(bundle)).name
    assert client.get(path).status_code == 200, "The test client now sends a path as written: asked_as_written is not needed any more."
    answer = asked_as_written(app, path)
    assert (answer.status_code, answer.text) == (404, NOT_FOUND)


def test_a_path_that_tries_to_leave_the_bundle_gives_nothing(app: FastAPI) -> None:
    """Each answer is pinned to the App's own 404, and a 400 does not pass: in-process, no parser stands in front of the wall, and the
    App answers each path itself. Its words hold no file, no code and no token."""
    answers = {path: (answer.status_code, answer.text) for path in OUT_OF_THE_BUNDLE for answer in [asked_as_written(app, path)]}
    assert answers == dict.fromkeys(OUT_OF_THE_BUNDLE, (404, NOT_FOUND))


def test_only_the_root_is_the_page(client: TestClient) -> None:
    """The root with a query is still the page: what a screen is stands after the #, which never reaches the server."""
    answer = client.get("/?x=1")
    assert answer.status_code == 200
    assert '<div id="root">' in answer.text


# ---- no answer is kept -----------------------------------------------------------------------------------------------------------------
def test_the_page_a_chunk_an_answer_and_a_refusal_all_say_no_store(client: TestClient, bundle: Files) -> None:
    """The browser keeps nothing, so a page never shows a morning that is over."""
    paths = ("/", "/" + entry_of(bundle), "/api/meta", f"/api/morning?day={PRACTICE}", START, "/api/morning?day=nowhere", "/no-such-file")
    for path in paths:
        answer = client.get(path)
        assert answer.headers.get("cache-control") == NOT_KEPT, f"{path} ({answer.status_code})"


def test_nothing_else_tells_a_browser_to_keep_an_answer(client: TestClient, bundle: Files) -> None:
    """No header a cache could keep an answer by, on a file of the bundle too."""
    for path in ("/", "/" + entry_of(bundle), "/api/meta"):
        headers = {name.lower() for name in client.get(path).headers}
        assert headers & {"etag", "last-modified", "expires", "age"} == set(), path
