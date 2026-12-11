"""What the desk does in a morning of the capture: the people, the addresses their changes go to, the body the page sends for each press,
and what a person reads off the App just before they press.

Each body is the one the page sends for the same press: the same fields, and a note or a reason only when one was written."""
from __future__ import annotations

from typing import Any

from desk_support import PRACTICE

from capture.recording import CaptureError, Morning, Recording

ANALYST = "Ana Ruiz"            # one of the deciders every morning's copy has saved, as an AOMC analyst
TRADER = {"name": "Tom Baker", "role": "execution_trader", "by": "Tom Baker"}     # as the page sends it for somebody new: no codes
NO_DIGEST = "0" * 64            # the digest of a text nobody was shown
DUE = ("not_ready", "ready_with_exceptions")
SHUT = ("closed", "not_due_yet")

DRAFT, EXPLANATION, BOARD, NOTES, SETTINGS, DESK = ("/api/drafts/decision", "/api/explanations/decision", "/api/board/decision",
                                                    "/api/notes", "/api/settings", "/api/desk")
FEEDBACK_FILE = "/api/feedback/file?path=%s"

Body = dict[str, Any]


# ---- the bodies a person sends -----------------------------------------------------------------------------------------------------
def with_note(body: Body, note: str) -> Body:
    return {**body, "note": note} if note else body


def decision_on(draft: Body, decision: str = "approved", by: str = ANALYST, note: str = "") -> Body:
    return with_note({"day": PRACTICE, "draft": draft["name"], "decision": decision, "by": by, "sha256": draft["sha256"]}, note)


def word_on(explanation: Body, decision: str = "confirmed", by: str = ANALYST, note: str = "") -> Body:
    return with_note({"day": PRACTICE, "item_id": explanation["item_id"], "decision": decision, "by": by,
                      "digest": explanation["digest"]}, note)


def saying_who(person: Body) -> Body:
    """What the page sends when somebody the desk has saved says who they are: the name, the role, and the codes on their record."""
    return {"name": person["name"], "role": person["role"], "by": person["name"], "codes": person["codes"]}


def hold_or_trade(market: Body, decision: str, by: str = TRADER["name"]) -> Body:
    """What the page sends for a market of the board: with the digest of what the person read, when the board gives one."""
    body = {"day": PRACTICE, "market": market["mic"], "decision": decision, "by": by}
    return {**body, "digest": market["digest"]} if "digest" in market else body


def note_on(kind: str, about: str, text: str, by: str = ANALYST) -> Body:
    return {"day": PRACTICE, "about": {"kind": kind, "id": about}, "text": text, "by": by}


# ---- what a person reads just before they press ------------------------------------------------------------------------------------
def waiting_drafts(m: Recording) -> dict[str, Body]:
    """{name: draft} of the drafts the App holds for a decision now, read without keeping the answer."""
    return {draft["name"]: draft for draft in m.case.read(f"/api/morning?day={PRACTICE}")["decide"]["drafts"]}


def board_now(m: Recording) -> Body:
    """The board as the App holds it now, read without keeping the answer."""
    board: Body = m.case.read(f"/api/board?day={PRACTICE}")
    return board


def market_with(board: Body, statuses: tuple[str, ...]) -> Body:
    """The first market of a board whose status is one of these, as the board gives it."""
    found = [market for market in board["markets"] if market["status"] in statuses]
    if not found:
        raise CaptureError(f"The board has no market that is {' or '.join(statuses)}.")
    return found[0]


def limit_key(m: Recording) -> str:
    """The limit nobody has set yet: the one a person sets in the morning."""
    limits = m.case.read(f"/api/controls?day={PRACTICE}")["limits"]
    return str(next(limit["key"] for limit in limits if limit["value"] is None))


# ---- saying who you are ------------------------------------------------------------------------------------------------------------
def said_who(m: Recording, moment: str, **names: str) -> None:
    """Somebody the desk has saved says who they are on the page, before they decide: `analyst="Ana Ruiz"` is kept as
    `<moment>.desk-analyst`."""
    saved = {person["name"]: person for person in m.case.read(DESK)["people"]}
    for what, name in names.items():
        m.send(f"{moment}.desk-{what}", "PUT", DESK, saying_who(saved[name]))


def a_trader_is_saved(case: Morning) -> None:
    """Somebody whose role may decide hold or trade says who they are, and the answer is not kept."""
    answer = case.api("PUT", DESK, TRADER)
    if answer.status_code != 200:
        raise CaptureError(f"The trader could not be saved ({answer.status_code}): {answer.text[:300]}")
