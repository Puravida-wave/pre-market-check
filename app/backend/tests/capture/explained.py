"""The moments of a morning on which the agents explained an item away: the explanation a person has to confirm before anything is
approved, and, on an App of its own, what the newer rows of the contract refuse."""
from __future__ import annotations

from desk_support import PRACTICE

from capture.agents import an_item_explained_away
from capture.desk import (
    ANALYST,
    BOARD,
    DRAFT,
    DUE,
    EXPLANATION,
    FEEDBACK_FILE,
    NO_DIGEST,
    a_trader_is_saved,
    board_now,
    decision_on,
    hold_or_trade,
    market_with,
    said_who,
    word_on,
)
from capture.recording import Recording, Wanted, every_get

NOBODY_SAVED = "Nia Okoro"      # a name the desk has no role for
NO_SUCH_FILE = "nowhere/nothing.json"


# ---- an explanation of the agents' to confirm --------------------------------------------------------------------------------------
def an_explanation_waits(m: Recording) -> None:
    """A second morning: the agents explained one item away, so a person has a downgrade to confirm and the approval waits for it."""
    an_item_explained_away(m.case)
    every_get(m, "to-confirm")
    said_who(m, "to-confirm", analyst=ANALYST)


def the_explanation_is_confirmed(m: Recording) -> None:
    """The approval is refused while the explanation waits, a word on a text nobody was shown is refused, and then the person
    confirms what they read."""
    morning = m.case.read(f"/api/morning?day={PRACTICE}")["decide"]
    waiting, draft = morning["explanations"][0], morning["drafts"][0]
    m.send("refused.approval-blocked", "POST", DRAFT, decision_on(draft), 409)
    m.send("refused.explanation-changed", "POST", EXPLANATION, {**word_on(waiting), "digest": NO_DIGEST}, 409)
    m.send("confirmed.explanation", "POST", EXPLANATION, word_on(waiting, note="The broker's desk said so by phone."))
    every_get(m, "confirmed")


AN_EXPLANATION_TO_CONFIRM = (an_explanation_waits, the_explanation_is_confirmed)


# ---- what the newer rows of the contract refuse -----------------------------------------------------------------------------------
def what_must_be_refused(m: Recording) -> None:
    """A fifth morning, for the refusals an App that is behind the contract would answer with a yes: each is asked last, on a copy
    nothing else is recorded from, so a yes changes no other answer. The desk's log is read after them: each left its line."""
    case = m.case
    an_item_explained_away(case)
    a_trader_is_saved(case)
    morning = case.read(f"/api/morning?day={PRACTICE}")["decide"]
    waiting, draft = morning["explanations"][0], morning["drafts"][0]
    without = {key: value for key, value in word_on(waiting).items() if key != "digest"}
    m.when_served("refused.file-not-found", "GET", FEEDBACK_FILE % NO_SUCH_FILE, None, Wanted(404, "file_not_found"))
    m.when_served("refused.board-changed", "POST", BOARD, {**hold_or_trade(market_with(board_now(m), DUE), "hold"), "digest": NO_DIGEST},
                  Wanted(409, "board_changed"))
    m.when_served("refused.person-not-saved", "POST", EXPLANATION, word_on(waiting, by=NOBODY_SAVED), Wanted(403, "person_not_saved"))
    m.when_served("refused.bad-digest", "POST", EXPLANATION, without, Wanted(400, "bad_digest"))
    m.when_served("refused.bad-sha256", "POST", DRAFT,
                  {key: value for key, value in decision_on(draft, "rejected", note="No.").items() if key != "sha256"},
                  Wanted(400, "bad_sha256"))
    m.get("after-refusals.logs", f"/api/logs?day={PRACTICE}")
