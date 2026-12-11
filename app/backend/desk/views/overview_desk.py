"""The parts of GET /overview about what people do: what waits for a person, as GET /morning and GET /board say it, and the day's decisions
newest first, as GET /feedback holds them.

A draft waits while the engine says it is to be decided (premarket/days/reading.py `drafts_to_decide`), an explanation while it is to be
confirmed (`explanations_to_confirm`), and a market while the board says a hold or trade can be recorded for it and none is."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from premarket.days.reading import drafts_to_decide, explanations_to_confirm

from desk.views.feedback import newest_first
from desk.views.pieces import state_words
from desk.views.timeline import moment

if TYPE_CHECKING:
    from desk.sources import Source

Row = dict[str, Any]
DRAFT_WAITS = "Waits for a person to approve or reject it."
MARKET_WAITS = "%s, %s: waits for a person to hold or trade it."
DECISION_KEYS = ("what", "decision", "by", "role", "at")


def draft_waiting(draft: Row) -> Row:
    """A draft that waits, with the first reason it cannot be approved yet, else its out-of-date note, else that it waits."""
    sentence = (draft.get("blocked") or [None])[0] or draft.get("out_of_date_note") or DRAFT_WAITS
    return {"kind": "draft", "id": draft["name"], "name": draft["name"], "sentence": sentence}


def waiting_part(decide: Row, board: Row) -> list[Row]:
    """What waits for a person: the drafts, the explanations of the agents, then the markets due, in the board's order. `decide` is the
    morning's, and `board` one whose holds and trades could be read."""
    decided = {decision["market"] for decision in board["decisions"]}
    drafts = [draft_waiting(draft) for draft in drafts_to_decide({"drafts": decide["drafts"]})]
    explained = [{"kind": "explanation", "id": entry["item_id"], "name": entry.get("finding_id") or entry["item_id"],
                  "sentence": entry.get("explanation") or ""} for entry in explanations_to_confirm({"explained": decide["explanations"]})]
    markets = [{"kind": "market", "id": market["mic"], "name": market["name"],
                "sentence": MARKET_WAITS % (market["name"], state_words(market["status"]))}
               for market in board["markets"] if market["decidable"] and market["mic"] not in decided]
    return drafts + explained + markets


def decisions_part(source: Source, day: str) -> list[Row]:
    """Every decision of the day, newest first: a hold or trade on a market, on a draft, and on an explanation.

    A record keeps its time to the second, so a desk can take two decisions in one. Then the one written last comes first, wherever the
    second ends: in one file the later record, and between files a hold or trade before a draft's decision before an explanation's, the
    order a desk takes them in (a market is held or traded once its drafts are decided, a draft approved once what held it up is confirmed).
    The rows are put in that order here and the sort keeps it for decisions of one second. The files are read drafts first, so the first
    that cannot be read is named as before."""
    feedback = source.feedback
    drafts = [dict(row, what=row["draft"]) for row in newest_first(feedback.drafts(day))]
    explanations = [dict(row, what=row["item_id"]) for row in newest_first(feedback.explanations(day))]
    holds = [dict(row, what=row["market"]) for row in newest_first(feedback.holds(day))]
    return [{key: row.get(key) for key in DECISION_KEYS} for row in sorted(holds + drafts + explanations, key=moment, reverse=True)]
