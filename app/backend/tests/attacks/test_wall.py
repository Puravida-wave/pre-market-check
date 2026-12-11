"""The wall, for every request: only this server's own address is answered, every answer carries the page's rules and no CORS header,
every refusal is {"error": {"code", "message"}} in the server's own words, and a bug is a plain 500, never a stack trace.

Each is held on the App's own server."""
from __future__ import annotations

import pytest
from desk_support import CANARY, OWN, PORT, desk_log, error_of, refused, wall_headers_on
from fastapi.testclient import TestClient

from desk.core.context import DeskContext

UNKNOWN_METHODS = ("TRACE", "CONNECT", "PROPFIND", "BREW")
READS = ("/api/session", "/api/start", "/api/meta", "/api/version?day=practice", "/api/board?day=practice")   # the reads the App serves
API_DOCUMENT = ("/docs", "/docs/", "/redoc", "/openapi.json", "/docs/oauth2-redirect")      # where FastAPI serves its API document
# The App's Content-Security-Policy as it is sent, directive by directive, in its order: what the built page needs and nothing more.
APP_POLICY = "; ".join(("default-src 'self'", "script-src 'self'", "style-src 'self'", "img-src 'self' data:", "font-src 'self'",
                        "connect-src 'self'", "worker-src 'none'", "object-src 'none'", "base-uri 'none'", "form-action 'none'",
                        "frame-ancestors 'none'"))


# ---- the Host ----------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("host", [OWN, f"localhost:{PORT}", f"LOCALHOST:{PORT}"])
def test_only_this_servers_own_address_is_answered(client: TestClient, host: str) -> None:
    assert client.get("/api/meta", headers={"Host": host}).status_code == 200


@pytest.mark.parametrize("host", ["evil.example", f"evil.example:{PORT}", "127.0.0.1", "127.0.0.1:1", "localhost",
                                  f"127.0.0.1.evil.example:{PORT}", f"0.0.0.0:{PORT}", f"[::1]:{PORT}", ""])
def test_any_other_host_is_refused_with_the_address_to_open(client: TestClient, host: str) -> None:
    message = refused(client.get("/api/meta", headers={"Host": host}), 403, "bad_host")
    assert message == f"This address is not allowed. Open http://127.0.0.1:{PORT} instead."


@pytest.mark.parametrize("path", ["/", "/api/session", "/assets/x.js", "/api/morning", "/api/controls", "/api/nothing"])
def test_the_page_the_token_and_every_address_check_the_host_too(client: TestClient, path: str) -> None:
    refused(client.get(path, headers={"Host": "evil.example"}), 403, "bad_host")


@pytest.mark.parametrize("header", ["X-Forwarded-Host", "X-Host", "X-Original-Host", "X-Forwarded-Server", "Forwarded"])
def test_a_forwarded_host_does_not_stand_in_for_the_host(client: TestClient, header: str) -> None:
    value = f"host={OWN}" if header == "Forwarded" else OWN
    refused(client.get("/api/meta", headers={"Host": "evil.example", header: value}), 403, "bad_host")


@pytest.mark.parametrize("method", [*UNKNOWN_METHODS, "GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH", "HEAD"])
def test_the_host_is_checked_whatever_the_method(client: TestClient, method: str) -> None:
    answer = client.request(method, "/api/meta", headers={"Host": "evil.example"})
    assert answer.status_code == 403
    wall_headers_on(answer)


def test_a_refusal_at_the_wall_is_counted_on_the_desk_log_and_never_written_line_by_line(client: TestClient, context: DeskContext) -> None:
    for _ in range(25):
        client.get("/api/meta", headers={"Host": "evil.example"})
    lines = [line for line in desk_log(context.root) if line["source"] == "wall"]
    assert len(lines) == 1, lines
    assert lines[0]["text"] == "refused 1 request at the wall (bad_host)"
    assert lines[0]["blocked"] is True
    assert "evil.example" not in str(lines)


# ---- what every answer carries -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("path", [*READS, "/", "/assets/nope.js", "/api/nothing", "/api/version?day=nope", "/api/board?day=nope"])
def test_every_answer_carries_the_walls_headers_and_sets_nothing_in_the_browser(client: TestClient, path: str) -> None:
    wall_headers_on(client.get(path))


@pytest.mark.parametrize(("method", "path"), [("OPTIONS", "/api/meta"), ("DELETE", "/api/meta"), ("PUT", "/api/board"),
                                              ("POST", "/"), ("BREW", "/api/meta")])
def test_a_refusal_carries_the_walls_headers_too(client: TestClient, method: str, path: str) -> None:
    wall_headers_on(client.request(method, path))


@pytest.mark.parametrize(("method", "path"), [("GET", "/"), ("HEAD", "/"), ("GET", "/assets/nope.js"), ("GET", "/api/meta"),
                                              ("GET", "/api/nothing"), ("PUT", "/api/meta"), ("POST", "/"), ("GET", "/api/board?day=nope")])
def test_every_answer_carries_the_apps_own_policy_which_allows_only_what_the_page_needs(client: TestClient, method: str, path: str) -> None:
    """A departure from Practice's policy (premarket/practice/static.py CSP), which allows inline style ('unsafe-inline'), images and
    workers
    from blob: and fonts from data:. The App's page has no style attribute and no <style> tag, and React sets a style through the CSSOM,
    which the policy does not govern; its only images that are not files are data: SVGs, and it has no worker, no blob and no font. A
    worker-src left out would fall back to script-src 'self', so it is 'none'. The parser's own answers go out with the same rules
    (desk/core/protocol.py, by the wall's `with_rules`)."""
    answer = client.request(method, path)
    assert answer.headers["content-security-policy"] == APP_POLICY, (method, path)


@pytest.mark.parametrize("path", [*API_DOCUMENT, *(f"/api{path}" for path in API_DOCUMENT)])
def test_no_api_document_and_none_of_its_pages_is_served(client: TestClient, path: str) -> None:
    """FastAPI serves its API document, and the pages that show it, at these addresses unless it is told not to (desk/main.py create_app);
    `python3 -m desk.openapi` writes the document instead. An address outside /api is the page's, which has no such file, and one inside
    is FastAPI's, which has no such endpoint."""
    answer = client.get(path)
    if path.startswith("/api/"):
        refused(answer, 404, "not_found")
    else:
        assert (answer.status_code, answer.text) == (404, "Not found.\n")
    wall_headers_on(answer)
    for word in ("swagger", "redoc", "openapi"):
        assert word not in answer.text.lower(), (path, word)


def test_no_answer_carries_a_cors_header_and_a_preflight_gets_nothing(client: TestClient) -> None:
    preflight = {"Origin": "https://evil.example", "Access-Control-Request-Method": "PUT",
                 "Access-Control-Request-Headers": "content-type,x-app-token"}
    for answer in (client.options("/api/meta"), client.options("/api/meta", headers=preflight),
                   client.get("/api/meta", headers={"Origin": "https://evil.example"})):
        assert not [name for name in answer.headers if name.lower().startswith("access-control-")], answer.headers
    refused(client.options("/api/meta", headers=preflight), 405, "method_not_allowed")


def test_the_server_says_no_word_of_python_and_closes_every_connection(client: TestClient) -> None:
    answer = client.get("/api/meta")
    assert "python" not in answer.headers.get("server", "").lower()
    assert "uvicorn" not in answer.headers.get("server", "").lower()
    assert answer.headers["connection"] == "close"


@pytest.mark.parametrize("path", READS)
def test_no_read_can_be_wrapped_in_a_call_of_another_sites_script(client: TestClient, path: str) -> None:
    answer = client.get(f"{path}{'&' if '?' in path else '?'}callback=steal&jsonp=steal&cb=steal")
    assert answer.headers["content-type"] == "application/json; charset=utf-8"
    assert not answer.text.lstrip().startswith("steal")


# ---- addresses and methods ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("method", "path"), [("GET", "/api/nothing"), ("GET", "/api/"), ("GET", "/api"), ("PUT", "/api/meta"),
                                              ("DELETE", "/api/meta"), ("POST", "/api/meta"), ("PATCH", "/api/meta"),
                                              ("GET", "/api/settings"), ("DELETE", "/api/desk"), ("GET", "/api/notes"),
                                              ("GET", "/api/checks"), ("GET", "/api/runs/practice"),
                                              ("GET", "/api/scenarios/practice/files"),
                                              ("GET", "/api/meta/"), ("GET", "/api/m%65ta"), ("HEAD", "/api/meta")])
def test_unknown_and_wrong_method_addresses_answer_in_the_refusal_shape(client: TestClient, method: str, path: str) -> None:
    answer = client.request(method, path, json={} if method not in ("GET", "HEAD") else None)
    assert answer.status_code in (404, 405), (method, path, answer.status_code)
    if method != "HEAD":
        error_of(answer)
    assert "location" not in answer.headers


def test_a_wrong_method_and_an_unknown_address_say_so_in_plain_words(client: TestClient) -> None:
    assert refused(client.put("/api/meta", json={}), 405, "method_not_allowed") == "This address does not answer to PUT."
    assert refused(client.get("/api/nothing"), 404, "not_found") == "There is nothing at this address."
    assert "allow" not in client.put("/api/meta", json={}).headers


@pytest.mark.parametrize("method", UNKNOWN_METHODS)
@pytest.mark.parametrize("path", ["/", "/api/meta", "/api/board"])
def test_a_method_the_server_does_not_know_gets_the_walls_own_refusal(client: TestClient, context: DeskContext, method: str,
                                                                       path: str) -> None:
    answer = client.request(method, path, headers={"Content-Type": "application/json", "X-App-Token": context.token}, content=b"{}")
    assert refused(answer, 405, "method_not_allowed") == f"This address does not answer to {method}."
    wall_headers_on(answer)


def test_a_trace_request_gets_back_nothing_it_sent(client: TestClient, context: DeskContext) -> None:
    answer = client.request("TRACE", "/api/meta", headers={"X-App-Token": context.token, "Cookie": f"session={CANARY}"})
    assert answer.status_code != 200
    for secret in (context.token, CANARY):
        assert secret not in answer.text
        assert secret not in str(answer.headers)


def test_a_field_named_twice_in_the_query_counts_once_and_the_first_counts(client: TestClient) -> None:
    refused(client.get("/api/version?day=nope&day=practice"), 404, "day_not_found")
    assert client.get("/api/version?day=practice&day=nope").status_code == 200


def test_a_header_that_names_another_method_does_not_turn_a_read_into_a_change(client: TestClient, context: DeskContext) -> None:
    for name in ("X-HTTP-Method-Override", "X-Method-Override", "X-HTTP-Method"):
        assert client.get("/api/meta?_method=PUT", headers={name: "PUT", "X-App-Token": context.token}).status_code == 200
        refused(client.post("/api/meta?_method=PUT", json={}, headers={name: "PUT"}), 405, "method_not_allowed")


# ---- a bug -------------------------------------------------------------------------------------------------------------------------
def test_a_bug_never_shows_a_stack_trace_or_a_path(client: TestClient, context: DeskContext, monkeypatch: pytest.MonkeyPatch,
                                                   capsys: pytest.CaptureFixture[str]) -> None:
    def broken(_source: object) -> dict[str, object]:
        raise RuntimeError(f"boom in {context.root}")

    monkeypatch.setattr("desk.api.session.meta_answer", broken)
    answer = client.get("/api/meta")
    message = refused(answer, 500, "internal")
    assert message == "The app hit a problem it did not expect. The terminal where it runs has the details."
    assert "boom" not in answer.text
    assert str(context.root) not in answer.text
    wall_headers_on(answer)
    assert "boom" in capsys.readouterr().err
    monkeypatch.undo()
    assert client.get("/api/meta").status_code == 200


def test_an_answer_that_breaks_its_own_contract_is_a_plain_500_and_never_sent(client: TestClient, monkeypatch: pytest.MonkeyPatch,
                                                                               capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr("desk.api.session.version_answer", lambda _source, _day: {"version": "v", "secret": "kept"})
    answer = client.get("/api/version?day=practice")
    refused(answer, 500, "internal")
    assert "kept" not in answer.text
    assert "secret" in capsys.readouterr().err
