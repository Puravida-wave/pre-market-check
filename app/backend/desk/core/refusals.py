"""Every refusal the App's own layers give, in one place: the parser's own (desk/core/protocol.py), a read's and a change's
(desk/core/changes.py), and what an endpoint refuses in what it was asked (desk/core/asked.py); and the counting of the refusals at the
wall on the desk log. The refusals at the wall itself (a Host, an Origin, a token, a body, an address the App has nothing at, a bug) are
Practice's, in its words, from premarket/practice/wall.py, which both servers stand behind.

A refusal is the engine's ApiError (status, snake_case code, one plain sentence), answered as {"error": {"code", "message"}}. The refusals
of the services and of the engine (no such day, a person nobody saved, a draft that changed) are theirs, and raise the same ApiError."""
from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING

from premarket.practice.common import ApiError

from desk.sources.desk_log import LOG_FULL, LOG_UNWRITABLE, UNWRITABLE
from desk.sources.desk_log import NAME as LOG_NAME

if TYPE_CHECKING:
    from desk.core.context import DeskContext
    from desk.sources.unreadable import RefusedError

COUNTED_CODES = frozenset({"bad_host", "bad_origin", "bad_token", "bad_content_type",     # what the wall refuses
                           "bad_body", "body_too_big", "bad_json"})                         # and a body that cannot be read
# What each word of the seam's refusals is as an answer.
SEAM_STATUS = MappingProxyType({"bad_name": 400, "bad_path": 400, "day_not_found": 404, "file_not_found": 404, "no_run": 409,
                                "run_not_finished": 409, "board_unreadable": 409, "file_too_big": 409, "not_text": 409})
NOT_A_PAGE = "The page must be a whole number from 1 up. Page 1 holds the newest rows."
NOT_AN_ORDER = "The order of the timeline must be `oldest` (oldest first) or `newest` (newest first)."
PAST_THE_LAST = "There is no page %d: the pages run from 1 to %d."
ONLY_ONE = "There is no page %d: the only page is 1."
NOT_A_CURSOR = ("The cursor is not one this server gave for this day, or names lines it no longer holds. Read the log again with no "
                "`after`.")
RECORD_UNWRITABLE = "The record could not be written, so nothing was recorded. The desk log says so."
WAITED = ("Another action is still at work on the desk, such as a run of the checks, and this one waited %g seconds for it. Nothing was "
          "done: try again when it has finished.")
RECORD_UNWRITABLE_UNSAID = ("The record could not be written, so nothing was recorded. The desk log could not say so: its line of this "
                            "change stands alone.")


# ---- the parser, before the wall -------------------------------------------------------------------------------------------------------
def unreadable_request() -> ApiError:
    """A request the HTTP parser could not read at all (desk/core/protocol.py): it never reached the wall."""
    return ApiError(400, "bad_request", "The request is not one this server understands.")


def busy() -> ApiError:
    """A request past the most the App takes at once (desk/core/protocol.py): it never reached the wall."""
    return ApiError(503, "busy", "The app has too many requests at once. Wait a moment and try again.")


# ---- what an endpoint was asked ------------------------------------------------------------------------------------------------------
def no_such_process() -> ApiError:
    """A process the App does not know by the id asked for: it never started one by it, or has let it go (it keeps the newest 50)."""
    return ApiError(404, "not_found", "The App knows no process by this id. It keeps the newest 50 it started since it started.")


def not_a_cursor() -> ApiError:
    """A cursor of the live log that does not parse, is not one the server gave for the day, or names what it no longer holds."""
    return ApiError(400, "bad_cursor", NOT_A_CURSOR)


def seam_refused(problem: RefusedError) -> ApiError:
    """The seam's refusal as an answer: its word as the `code`, its sentence as the message."""
    return ApiError(SEAM_STATUS[problem.code], problem.code, str(problem))


def digest_needed(code: str, what: str, key: str) -> ApiError:
    """A decision that does not say what the person read: it would not say what was decided on."""
    return ApiError(400, code, f"Say which {what} you read, with its digest (`{key}`). Nothing was recorded.")


def not_a_page() -> ApiError:
    """A page of the history that is not a whole number from 1 up."""
    return ApiError(400, "bad_page", NOT_A_PAGE)


def not_an_order() -> ApiError:
    """An order of the timeline that is neither `oldest` nor `newest`."""
    return ApiError(400, "bad_order", NOT_AN_ORDER)


def no_such_page(page: int, pages: int) -> ApiError:
    """A page past the last of the history's `pages`."""
    return ApiError(400, "bad_page", ONLY_ONE % page if pages == 1 else PAST_THE_LAST % (page, pages))


# ---- a read and a change -------------------------------------------------------------------------------------------------------------
def unreadable(sentence: str) -> ApiError:
    """A file the answer needs that cannot be read, named in the sentence."""
    return ApiError(409, "unreadable", sentence)


def file_not_found(sentence: str) -> ApiError:
    """A file that is not one the listing gives."""
    return ApiError(404, "file_not_found", sentence)


def no_room_on_the_log(code: str, sentence: str) -> ApiError:
    """The desk log cannot take the change's line (DeskLog.room): full (409), or not writable (503)."""
    return ApiError(409 if code == LOG_FULL else 503, code, sentence)


def log_unwritable() -> ApiError:
    """The desk log cannot be written, so no change can be recorded."""
    return ApiError(503, LOG_UNWRITABLE, UNWRITABLE % LOG_NAME)


def record_unwritable(said: bool) -> ApiError:
    """The line was written and the record could not be; `said` is whether a second line on the desk log says so."""
    return ApiError(503, "record_unwritable", RECORD_UNWRITABLE if said else RECORD_UNWRITABLE_UNSAID)


def waited_too_long(seconds: float | None) -> ApiError:
    """A change that waited `seconds` for the one before it, such as a run of the checks, and did nothing (desk/core/changes.py)."""
    return ApiError(409, "run_in_progress", WAITED % (seconds or 0))


def unreadable_change(problem: Exception) -> ApiError:
    """A change that needs a file that cannot be read: the file is named, and nothing was recorded."""
    return ApiError(409, "unreadable", f"{problem} Nothing was recorded.")


def count_at_the_wall(context: DeskContext, code: str) -> None:
    """Count a refusal at the wall (and of a body that cannot be read) on the desk log: a page on another site that knocks a thousand times
    is one counted line, never a thousand. Any other refusal is not counted here. It reads the copy, so it blocks: call it from a worker
    thread."""
    if code in COUNTED_CODES:
        with context.guard.reading():
            context.log.wall(code)
