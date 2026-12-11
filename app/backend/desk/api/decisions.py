"""What a person decides: a hold or trade (POST /board/decision), a draft approved or rejected (POST /drafts/decision), an explanation of
the agent's confirmed or refused (POST /explanations/decision), and a note on a market, an item or a draft (POST /notes).

Each is `recording` (desk/core/changes.py): every check first, then the desk log's line, then the record, under the write lock with the
copy held for reading; a refusal is one blocked line and nothing recorded; once the record is made and answered, the history takes in what
was recorded. Each takes its body as `body: ChangeBody`: the wall's checks of a change, then the services judge the JSON."""
from __future__ import annotations

from fastapi import APIRouter
from premarket.practice.runs import decide

from desk.api.params import A_DAYS_CHANGE, refusals
from desk.core.asked import body_of, day_of, from_seam, need_digest
from desk.core.changes import recording
from desk.core.checks import ChangeBody
from desk.core.context import Context
from desk.schemas.board import Board
from desk.schemas.decisions import DraftDecided, ExplanationDecided, NoteKept
from desk.services import notes, records
from desk.views.board import board_answer
from desk.views.desk import note_answer

router = APIRouter(prefix="/api", tags=["decisions"])


@router.post("/board/decision", responses=refusals(*A_DAYS_CHANGE))
def post_board_decision(ctx: Context, body: ChangeBody) -> Board:
    """`{"day"?, "market", "decision": "hold" or "trade", "by", "digest"}`: an execution trader holds or trades a market, on the `digest` of
    the market as they read it. Answers the board. 400 `bad_digest` without a digest; 409 `board_changed` when the market is no longer the
    one that was read; 403 `role_not_allowed` for anyone but a saved execution trader; 409 `nothing_to_decide` for a market that is closed
    or not due yet; 404 `market_not_found`; 409 `no_run` before the checks have run."""
    with recording(ctx, body) as desk:
        fields = body_of(body)
        day = day_of(desk, fields)
        records.hold_or_trade(desk, day, fields, need_digest(fields, "digest", "bad_digest", "market"))
        return board_answer(from_seam(lambda: desk.source.run.board(day)))


@router.post("/drafts/decision", responses=refusals(*A_DAYS_CHANGE))
def post_draft_decision(ctx: Context, body: ChangeBody) -> DraftDecided:
    """`{"day"?, "draft", "decision": "approved" or "rejected", "by", "note"?, "sha256", "text"?}`: an AOMC analyst approves or rejects a
    draft, on the `sha256` of the agent's draft as they read it, by the same code as `premarket approve`. `text`, with an approval only, is
    their own version of the draft: the record keeps it (`edited` true, `text`, `text_sha256`), the agent's draft is never changed, and the
    version is held to the checks a draft's text is held to. 400 `bad_sha256` without one, 400 `bad_text`, 400 `name_needed`, 403
    `role_not_allowed`, 409 `approval_blocked` with the reasons (a reject is never blocked), 409 `draft_changed`."""
    with recording(ctx, body) as desk:
        fields = body_of(body)
        day = day_of(desk, fields)
        need_digest(fields, "sha256", "bad_sha256", "text of the draft")
        return decide(desk, day, fields)


@router.post("/explanations/decision", responses=refusals(*A_DAYS_CHANGE))
def post_explanation_decision(ctx: Context, body: ChangeBody) -> ExplanationDecided:
    """`{"day"?, "item_id", "decision": "confirmed" or "refused", "by", "note"?, "digest"}`: a saved person confirms or refuses one of the
    agent's explanations, on the `digest` they read, by the same code as `premarket confirm`. 400 `bad_digest` without one, 403
    `person_not_saved`, 409 `explanation_changed`, 404 `not_explained`. Any saved person may: the desk's roles name no role for this."""
    with recording(ctx, body) as desk:
        fields = body_of(body)
        day = day_of(desk, fields)
        need_digest(fields, "digest", "bad_digest", "explanation")
        return records.confirm_explanation(desk, day, fields)


@router.post("/notes", responses=refusals(*A_DAYS_CHANGE))
def post_note(ctx: Context, body: ChangeBody) -> NoteKept:
    """`{"day"?, "about": {"kind": "market", "item" or "draft", "id"}, "text", "by"}`: a note of 1 to 500 characters on a market of the
    board, an item of the run or a draft of the run (by its name as To decide lists it), under the person's own name, with the role they
    saved or null. 400 `bad_note`, 400 `name_needed`, 404 `not_in_this_run`, 409 `no_run`, 409 `notes_unreadable`."""
    with recording(ctx, body) as desk:
        fields = body_of(body)
        return note_answer(notes.add_note(desk, day_of(desk, fields), fields))
