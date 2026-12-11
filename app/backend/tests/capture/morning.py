"""The moments of a morning with nothing wrong: one sandbox morning in the order a desk meets it, from before anything ran to the sandbox
made again, and the App in real mode before anything ran. THE_MORNING is that order: each step leaves the App as the next one finds it."""
from __future__ import annotations

from desk_support import PRACTICE
from premarket.sdk import Desk

from capture.agents import DRAFTS, drafts_to_decide
from capture.desk import (
    ANALYST,
    BOARD,
    DESK,
    DRAFT,
    DUE,
    FEEDBACK_FILE,
    NO_DIGEST,
    NOTES,
    SETTINGS,
    SHUT,
    TRADER,
    board_now,
    decision_on,
    hold_or_trade,
    limit_key,
    market_with,
    note_on,
    said_who,
    waiting_drafts,
)
from capture.recording import FEEDBACK_FILES, Recording, every_get

TEXT_FILE = "context/handover.md"
NO_SUCH_DAY = "nowhere"
LATER = "14:15"                 # a time of the practice day the agents have not seen
CHECKS, AGENTS, AGENTS_STOP = "/api/checks", "/api/agents", "/api/agents/stop"
SCHEDULER_START, SCHEDULER_STOP = "/api/scheduler/start", "/api/scheduler/stop"
PROCESSES, A_PROCESS = f"/api/processes?day={PRACTICE}", "/api/processes/%s"     # the day's processes, and one by the id a POST gave
BY = {"day": PRACTICE, "by": ANALYST}       # what the page sends for a press on a day: the day, and who pressed
# What is for the sandbox's copy alone, each refused in real mode: (its name, the address, the body the page sends).
SANDBOX_TOOLS = (("saved-run", "/api/sandbox/saved-run", {"day": PRACTICE}), ("reset", "/api/sandbox/reset", {"by": ANALYST}),
                 ("checks-at", CHECKS, {**BY, "at": LATER}))


# ---- the morning, in the order a desk meets it ------------------------------------------------------------------------------------
def nothing_ran(m: Recording) -> None:
    every_get(m, "nothing-ran", board=409)
    m.get("nothing-ran.session", "/api/session")
    m.get("nothing-ran.desk", DESK)
    m.get("nothing-ran.file-text", f"/api/days/{PRACTICE}/file?path={TEXT_FILE}")
    m.get("refused.day-not-found", f"/api/morning?day={NO_SUCH_DAY}", 404)
    m.send("refused.no-saved-run", "POST", "/api/sandbox/saved-run", {"day": PRACTICE}, 404)     # the copy has none: nothing is loaded


def nothing_works_yet(m: Recording) -> None:
    """What the desk is told before anything runs: no agents before the checks, no scheduler with only the example's jobs, and nothing
    to stop."""
    m.send("refused.no-run.agents", "POST", AGENTS, BY, 409)
    m.send("refused.no-schedule", "POST", SCHEDULER_START, {"by": ANALYST}, 409)
    m.send("refused.nothing-running.agents", "POST", AGENTS_STOP, BY, 409)
    m.send("refused.nothing-running.scheduler", "POST", SCHEDULER_STOP, {"by": ANALYST}, 409)


def who_you_are(m: Recording) -> None:
    m.send("who.desk", "PUT", DESK, TRADER)
    m.get("who.meta", "/api/meta")
    m.send("refused.only-your-own-role", "PUT", DESK, {**TRADER, "by": ANALYST}, 403)
    m.send("refused.bad-desk", "PUT", DESK, {**TRADER, "role": "nobody"}, 400)


def the_checks_ran(m: Recording) -> None:
    """The checks at the day's own clock, which is what the page's "Run the checks" asks for: no time of day is sent. The day's list of
    processes then holds the checks, done with their six steps, after the saved run the copy did not have; the checks' own entry gives
    all the engine printed. An id the App does not know is refused."""
    m.send("refused.bad-at", "POST", CHECKS, {**BY, "at": "25:99"}, 400)
    ran = m.send("checks-ran.checks", "POST", CHECKS, BY)
    every_get(m, "checks-ran")
    m.get("checks-ran.process", A_PROCESS % ran["process"])
    m.get("refused.no-such-process", A_PROCESS % "p0", 404)


def a_morning_to_decide(m: Recording) -> None:
    drafts_to_decide(m.case)
    every_get(m, "to-decide")
    for what, (name, _) in zip(("feedback-file", "feedback-file-text"), FEEDBACK_FILES, strict=True):
        m.when_served(f"to-decide.{what}", "GET", FEEDBACK_FILE % name)
    said_who(m, "to-decide", analyst=ANALYST, trader=TRADER["name"])


def the_desk_is_refused(m: Recording) -> None:
    """Every refusal a screen shows a sentence for, asked of the morning to decide. Each leaves one blocked line in the desk's log."""
    board = board_now(m)
    waiting = waiting_drafts(m)[DRAFTS[2]]
    m.send("refused.role-not-allowed.draft", "POST", DRAFT, decision_on(waiting, by=TRADER["name"]), 403)
    m.send("refused.name-needed", "POST", DRAFT, decision_on(waiting, by=""), 400)
    m.send("refused.draft-changed", "POST", DRAFT, {**decision_on(waiting), "sha256": NO_DIGEST}, 409)
    m.send("refused.role-not-allowed.board", "POST", BOARD, hold_or_trade(market_with(board, DUE), "hold", by=ANALYST), 403)
    m.send("refused.nothing-to-decide", "POST", BOARD, hold_or_trade(market_with(board, SHUT), "hold"), 409)
    m.send("refused.bad-note", "POST", NOTES, note_on("market", market_with(board, DUE)["mic"], ""), 400)
    m.send("refused.bad-setting", "PUT", SETTINGS, {"key": limit_key(m), "value": "5", "by": ANALYST}, 400)


def drafts_decided(m: Recording) -> None:
    waiting = waiting_drafts(m)
    m.send("decided.draft-approved", "POST", DRAFT, decision_on(waiting[DRAFTS[0]], note="Checked against the file."))
    m.send("decided.draft-rejected", "POST", DRAFT,
           decision_on(waiting[DRAFTS[1]], "rejected", note="Say which instruction, and since when."))
    every_get(m, "decided")


def held_then_traded(m: Recording) -> None:
    """Hold, then trade, each on the board as it was read just before: the second decision reads the board again."""
    m.send("held.board-decision", "POST", BOARD, hold_or_trade(market_with(board_now(m), DUE), "hold"))
    m.get("held.feedback", f"/api/feedback?day={PRACTICE}")
    m.send("traded.board-decision", "POST", BOARD, hold_or_trade(market_with(board_now(m), DUE), "trade"))
    m.get("traded.board", f"/api/board?day={PRACTICE}")
    m.get("traded.feedback", f"/api/feedback?day={PRACTICE}")


def notes_left(m: Recording) -> None:
    market = market_with(board_now(m), DUE)["mic"]
    item = Desk(m.case.repo).items(PRACTICE, "missing_evidence")[0].item_id
    m.send("noted.note-market", "POST", NOTES, note_on("market", market, "Platform Support is on it.", by=TRADER["name"]))
    m.send("noted.note-item", "POST", NOTES, note_on("item", item, "Ask again after the open."))
    m.get("noted.feedback", f"/api/feedback?day={PRACTICE}")


def scored(m: Recording) -> None:
    """The run scored against its answer key and its path checked, then the day's timeline as the file an audit downloads."""
    m.send("scored.tests-score", "POST", "/api/tests/score", BY)
    m.send("scored.tests-path", "POST", "/api/tests/path", BY)
    m.get("scored.evals", f"/api/evals?day={PRACTICE}")
    m.get("scored.logs-export", f"/api/logs/export?day={PRACTICE}")


def a_limit_set(m: Recording) -> None:
    """A person sets a limit under their own name. The value goes as the text they typed, as the page sends it."""
    m.send("limit-set.setting", "PUT", SETTINGS, {"key": limit_key(m), "value": "0.85", "by": ANALYST, "why": "The desk's own number."})
    every_get(m, "limit-set")


def a_time_nobody_tried(m: Recording) -> None:
    """The checks again at a time of the day the agents have not seen: other markets are due, and the first run is an earlier one."""
    m.send("later.checks", "POST", CHECKS, {**BY, "at": LATER})
    every_get(m, "later")


def the_sandbox_starts_again(m: Recording) -> None:
    """The last thing of the morning: the copy is made again from the repo, and what was decided in the old one went with it."""
    m.send("started-again.sandbox-reset", "POST", "/api/sandbox/reset", {"by": ANALYST})
    every_get(m, "started-again", board=409)


# One sandbox morning from before anything ran to a limit set, with everything the desk said on its record, then the checks at another
# time, and then the sandbox made again.
THE_MORNING = (nothing_ran, nothing_works_yet, who_you_are, the_checks_ran, a_morning_to_decide, the_desk_is_refused, drafts_decided,
               held_then_traded, notes_left, scored, a_limit_set, a_time_nobody_tried, the_sandbox_starts_again)


# ---- real mode ---------------------------------------------------------------------------------------------------------------------
def real_mode(m: Recording) -> None:
    """The App in real mode before anything ran, and each tool of the sandbox refused there."""
    every_get(m, "real", board=409)
    for name, path, body in SANDBOX_TOOLS:
        m.send(f"refused.sandbox-only.{name}", "POST", path, body, 403)
