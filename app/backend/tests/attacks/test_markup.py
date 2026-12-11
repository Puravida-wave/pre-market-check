"""Markup stored in the App comes back as data, never as a page. What a person types (a note, the reason for a limit, a name on the desk,
the note on a decision), what the agents write (a draft) and what arrives with the data (a file of the day's context) may hold a
`<script>`: each is kept letter for letter and read back through every GET as JSON that says so and tells the browser not to guess its
type; a page or a picture in a day's folder is never served; and the App's own page at / never holds what was stored. Each is asked in the
sandbox and on the record.

That the page shows such text as text, drawing and running nothing of it, is the web page's, held by
app/frontend/src/contract/lessons.test.ts."""
from __future__ import annotations

from urllib.parse import quote

import httpx
from attacking_support import MARKUP, READS, ZED, Attacked, refused_as
from deciding_support import ANALYST, DRAFT, passed_cite_check, run_checks, write_draft, write_findings
from desk_support import JSON, LIMIT, PRACTICE, done, strings_in

CANARY = "XSS-CANARY"          # the word inside MARKUP: a page that held it would hold the script
KEPT_IN = (f"/api/morning?day={PRACTICE}", f"/api/feedback?day={PRACTICE}", f"/api/controls?day={PRACTICE}", "/api/desk",
           f"/api/logs?day={PRACTICE}")
A_FILE = f"/api/days/{PRACTICE}/file?path="


def json_only(answer: httpx.Response, about: object) -> None:
    """The answer is JSON, says so, and tells the browser not to guess otherwise."""
    assert answer.status_code == 200, (about, answer.text[:300])
    assert answer.headers.get("content-type") == JSON, about
    assert answer.headers.get("x-content-type-options") == "nosniff", about


def stored_everywhere(desk: Attacked) -> None:
    """MARKUP in a draft the agents wrote, then in every change a person makes that keeps their words: each change must work."""
    run_checks(desk.app)
    write_findings(desk.root)
    write_draft(desk.root, DRAFT, f"# To Broker\n\n{MARKUP}\n")
    passed_cite_check(desk.root)
    done(desk.post("/api/notes", desk.note_body(text=MARKUP)))
    done(desk.put("/api/settings", {"key": LIMIT, "value": 0.85, "by": ANALYST, "why": MARKUP}))
    done(desk.put("/api/desk", dict(ZED, name=MARKUP, by=MARKUP)))
    done(desk.post("/api/drafts/decision", desk.draft_body(decision="rejected", note=MARKUP)))


def test_markup_stored_through_every_change_comes_back_as_json_letter_for_letter_and_never_on_the_page(desk: Attacked) -> None:
    stored_everywhere(desk)
    for path in READS:
        json_only(desk.get(path), path)
    for path in KEPT_IN:
        assert any(MARKUP in text for text in strings_in(desk.read(path))), path
    page = desk.get("/")
    assert (page.status_code, page.headers.get("content-type", "").split(";")[0]) == (200, "text/html")
    assert CANARY not in page.text


def test_a_file_of_the_days_context_holding_markup_is_text_in_json_and_a_page_or_a_picture_is_never_served(desk: Attacked) -> None:
    folder = desk.root / "inputs" / PRACTICE / "context"
    for name in ("x.md", "x.html", "x.svg"):
        (folder / name).write_text(MARKUP + "\n", encoding="utf-8")
    answer = desk.get(A_FILE + quote("context/x.md", safe=""))
    json_only(answer, "context/x.md")
    assert (answer.json()["kind"], answer.json()["lines"]) == ("text", [MARKUP])
    for name in ("x.html", "x.svg"):
        not_served = desk.get(A_FILE + quote(f"context/{name}", safe=""))
        refused_as(not_served, (404, "file_not_found"), about=name)
        assert CANARY not in not_served.text, name
