"""What a change needs before it runs, and the desk log's line before its record.

Phase A serves no change yet, so these tests add one change of their own (POST /api/probe) and run it as every change of the App will run:
behind the wall's checks (desk/core/checks.py: the Origin, the per-launch token, a JSON content type, then the body) and as every
endpoint runs a change (desk/core/changes.py `changing`: the desk log can take a line, the line before the record, one blocked line
for a refusal)."""
from __future__ import annotations

import hmac
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest import mock

import httpx
import pytest
from desk_support import OWN, PORT, client_of, desk_log, refused
from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from premarket.practice.common import ApiError

from desk.core.asked import body_of
from desk.core.changes import changing
from desk.core.checks import ChangeBody, change_body
from desk.core.context import Context, DeskApp, DeskContext, Options, open_context
from desk.main import create_app
from desk.settings import Settings

PROBE = "/api/probe"
RECORD = "probe.json"
GOOD = {"by": "Ana Ruiz", "note": "Seen."}
REFUSED_CODE = "refused_here"


def record_the_probe(app: DeskApp, body: dict[str, Any]) -> dict[str, bool]:
    """A change as the App's services make one: it checks, then records under the person's name, its line first."""
    if body.get("refuse"):
        raise ApiError(409, REFUSED_CODE, "This change is refused here. Nothing was recorded.")
    target = Path(app.root) / "runs" / RECORD

    def write() -> None:
        said = desk_log(Path(app.root))
        assert said, "the record was written before its line"
        assert said[-1]["text"] == "recorded the probe", "the record was written before its line"
        target.write_text(json.dumps(body), encoding="utf-8")

    app.store.record(write, body.get("by"), "probe", "recorded the probe")
    return {"ok": True}


probe = APIRouter()


@probe.post(PROBE)
def post_probe(ctx: Context, body: ChangeBody) -> dict[str, bool]:
    with changing(ctx, body) as desk:
        return record_the_probe(desk, body_of(body))


def with_probe(app: FastAPI) -> FastAPI:
    app.include_router(probe)
    return app


@pytest.fixture
def probing(app: FastAPI) -> Iterator[TestClient]:
    with client_of(with_probe(app)) as asking:
        yield asking


def send(client: TestClient, token: str | None, *, body: bytes = b'{"by": "Ana Ruiz"}', content_type: str | None = "application/json",
         headers: dict[str, str] | None = None) -> httpx.Response:
    sent = dict(headers or {})
    if token is not None:
        sent["X-App-Token"] = token
    if content_type is not None:
        sent["Content-Type"] = content_type
    return client.post(PROBE, content=body, headers=sent)


def recorded(context: DeskContext) -> bool:
    return (context.root / "runs" / RECORD).exists()


# ---- the token ---------------------------------------------------------------------------------------------------------------------
def test_a_change_with_the_token_is_made_and_its_line_comes_first(probing: TestClient, context: DeskContext) -> None:
    answer = send(probing, context.token, body=json.dumps(GOOD).encode())
    assert answer.status_code == 200, answer.text
    assert answer.json() == {"ok": True}
    assert recorded(context)
    assert desk_log(context.root)[-1]["actor"] == "Ana Ruiz"


def test_no_token_or_a_wrong_token_changes_nothing(probing: TestClient, context: DeskContext) -> None:
    for token in (None, "wrong", "", context.token[:-1], context.token + "x", context.token.swapcase(), context.token * 2,
                  "null", "undefined", f"{context.token} {context.token}", f"{context.token},{context.token}"):
        refused(send(probing, token), 403, "bad_token")
    assert not recorded(context)


def test_a_token_of_odd_bytes_is_refused_and_is_never_a_crash(probing: TestClient, context: DeskContext) -> None:
    for odd in ("t\xf6k\xe9n".encode("latin-1"), b"x" * 8000):
        answer = probing.post(PROBE, content=b"{}", headers={b"Content-Type": b"application/json", b"X-App-Token": odd})
        refused(answer, 403, "bad_token")
    assert not recorded(context)


def test_the_token_counts_only_in_its_own_header(probing: TestClient, context: DeskContext) -> None:
    token = context.token
    for headers, query, body in (({}, f"?token={token}&X-App-Token={token}", GOOD),
                                 ({}, "", dict(GOOD, token=token, **{"X-App-Token": token})),
                                 ({"Cookie": f"app-token={token}; X-App-Token={token}"}, "", GOOD),
                                 ({"Authorization": f"Bearer {token}"}, "", GOOD),
                                 ({"X-CSRF-Token": token, "X-XSRF-Token": token, "X-Token": token}, "", GOOD)):
        answer = probing.post(PROBE + query, json=body, headers=headers)
        refused(answer, 403, "bad_token")
    assert not recorded(context)


def test_the_token_is_compared_in_constant_time(probing: TestClient, context: DeskContext) -> None:
    wrong = "x" * len(context.token)
    with mock.patch.object(hmac, "compare_digest", wraps=hmac.compare_digest) as compared:
        refused(send(probing, wrong), 403, "bad_token")
    pairs = [set(call.args) for call in compared.call_args_list]
    assert {wrong.encode("ascii"), context.token.encode("ascii")} in pairs


def test_the_token_is_checked_before_anything_else_about_the_body(probing: TestClient) -> None:
    refused(send(probing, None, body=b"not json at all"), 403, "bad_token")


# ---- the content type --------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("content_type", ["text/plain", "application/x-www-form-urlencoded", "multipart/form-data", "", None,
                                          "application/jsonp", "text/json"])
def test_every_change_needs_a_json_content_type(probing: TestClient, context: DeskContext, content_type: str | None) -> None:
    message = refused(send(probing, context.token, content_type=content_type), 400, "bad_content_type")
    assert message == "Send the request as application/json."
    assert not recorded(context)


def test_a_json_content_type_with_a_charset_is_fine(probing: TestClient, context: DeskContext) -> None:
    assert send(probing, context.token, content_type="application/json; charset=utf-8").status_code == 200


# ---- the Origin --------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("origin", ["https://evil.example", f"http://evil.example:{PORT}", "null", f"http://127.0.0.1:{PORT}.evil.example",
                                    "http://127.0.0.1", f"https://127.0.0.1:{PORT}", "http://localhost:1", "file://"])
def test_a_change_from_another_site_is_refused(probing: TestClient, context: DeskContext, origin: str) -> None:
    message = refused(send(probing, context.token, headers={"Origin": origin}), 403, "bad_origin")
    assert message == "This request came from another site, so it was refused."
    assert not recorded(context)


@pytest.mark.parametrize("site", ["cross-site", "same-site"])
def test_a_change_the_browser_says_came_from_another_site_or_port_is_refused(probing: TestClient, context: DeskContext, site: str) -> None:
    refused(send(probing, context.token, headers={"Sec-Fetch-Site": site}), 403, "bad_origin")


@pytest.mark.parametrize("origin", [None, f"http://{OWN}", f"http://localhost:{PORT}", f"HTTP://LOCALHOST:{PORT}"])
def test_this_servers_own_origin_or_none_is_fine(probing: TestClient, context: DeskContext, origin: str | None) -> None:
    headers = {"Origin": origin} if origin else {}
    assert send(probing, context.token, headers=headers).status_code == 200


def test_the_origin_is_checked_before_the_token(probing: TestClient) -> None:
    refused(send(probing, None, headers={"Origin": "https://evil.example"}), 403, "bad_origin")


# ---- the body ----------------------------------------------------------------------------------------------------------------------
DEEP = b"[" * 100_000 + b"]" * 100_000


@pytest.mark.parametrize(("raw", "code"), [(b"{not json", "bad_json"), (b"\xff\xfe", "bad_json"), (DEEP, "bad_json"),
                                           (b'"text"', "bad_body"), (b"[1,2]", "bad_body"), (b"42", "bad_body"), (b"null", "bad_body")])
def test_a_body_that_is_not_json_or_not_an_object_is_refused_in_plain_words(probing: TestClient, context: DeskContext, raw: bytes,
                                                                             code: str) -> None:
    refused(send(probing, context.token, body=raw), 400, code)
    assert not recorded(context)


def test_a_body_that_is_too_big_is_refused(probing: TestClient, context: DeskContext) -> None:
    raw = b'{"text": "' + b"x" * (1024 * 1024 + 10) + b'"}'
    assert refused(send(probing, context.token, body=raw), 400, "body_too_big") == "The request is too big."


def test_a_body_sent_in_chunks_is_refused(probing: TestClient, context: DeskContext) -> None:
    answer = probing.post(PROBE, content=iter([b'{"by": ', b'"Ana Ruiz"}']),
                          headers={"Content-Type": "application/json", "X-App-Token": context.token})
    assert refused(answer, 400, "bad_body") == "Send the request body with a Content-Length."
    assert not recorded(context)


def test_a_change_with_no_body_reaches_its_handler_with_none(probing: TestClient, context: DeskContext) -> None:
    refused(send(probing, context.token, body=b""), 400, "bad_body")


# ---- the desk log ------------------------------------------------------------------------------------------------------------------
def test_a_refused_change_is_one_blocked_line_and_no_record(probing: TestClient, context: DeskContext) -> None:
    before = len(desk_log(context.root))
    refused(send(probing, context.token, body=json.dumps(dict(GOOD, refuse=True)).encode()), 409, REFUSED_CODE)
    added = desk_log(context.root)[before:]
    assert [(line["actor"], line["blocked"], line["text"]) for line in added] == [
        ("Ana Ruiz", True, "was refused: This change is refused here.")]
    assert not recorded(context)


def test_another_site_cannot_fill_the_desk_log(probing: TestClient, context: DeskContext) -> None:
    for _ in range(60):
        send(probing, context.token, headers={"Origin": "https://evil.example"})
        send(probing, None)
        send(probing, context.token, content_type="text/plain")
        probing.post(PROBE, json=GOOD, headers={"Host": "evil.example", "X-App-Token": context.token})
        send(probing, context.token, body=b"{not json")
    lines = desk_log(context.root)
    assert len(lines) <= 10, lines           # one line for each kind of refusal, and one more of each if a minute turned meanwhile
    assert {line["source"] for line in lines} == {"wall"}
    assert "evil.example" not in json.dumps(lines)
    assert not recorded(context)


def test_at_its_size_limit_the_log_takes_no_change(settings: Settings) -> None:
    full = open_context(settings, Options(log_limit=10))
    try:
        (full.root / "runs").mkdir(exist_ok=True)
        (full.root / "runs" / "desk.log.jsonl").write_text("x" * 20, encoding="utf-8")
        with client_of(with_probe(create_app(settings, full))) as asking:
            message = refused(send(asking, full.token, body=json.dumps(GOOD).encode()), 409, "log_full")
        assert "is full" in message
        assert not recorded(full)
    finally:
        full.stop()


# ---- every change of the App runs the wall's checks ----------------------------------------------------------------------------------
def test_every_route_that_changes_something_runs_the_walls_checks(app: FastAPI) -> None:
    routes = [route for route in with_probe(app).routes if isinstance(route, APIRoute) and route.methods - {"GET"}]
    assert routes, "the probe is not among the routes"
    for route in routes:
        called = [dependency.call for dependency in route.dependant.dependencies]
        assert change_body in called, f"{sorted(route.methods)} {route.path} does not run the wall's checks of a change"
