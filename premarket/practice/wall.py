"""The wall both servers stand behind: who may ask, the rules every answer goes out with, and the one plain sentence of each refusal at
the wall. Practice's server (premarket/practice/handler.py) and the desk App (app/backend/desk/core) both take them from here.

Every request passes the Host check. A change also passes, in this order of cheapness, the Origin check, the per-launch token, a JSON
content type, and then its body: a declared length of at most MAX_BODY, and JSON. Each check takes the value of a header as the request
carries it (None when it carries none) and raises the refusal; each server reads its headers, and sends its answer, its own way.

Where the App differs, it says so by a parameter: it refuses a page of the same site too (`refused_sites`), and it reads a Content-Length
as its parser, h11, holds it, digits and nothing else (`digits_only`). Practice reads one as int() does, so "+5", " 5" and "5_0" are
numbers to it, and "-5" is a body too big. Python standard library only, Python 3.9."""
from __future__ import annotations

import hmac
import re
from typing import Collection, Optional

from premarket.core.atomic import parse_json
from premarket.practice.common import ApiError

MAX_BODY = 1024 * 1024      # the most a change may send, and the most of a body nobody wanted that is read before the answer
TOKEN_HEADER = "X-App-Token"     # the header a change carries this launch's token in
JSON_MEDIA = "application/json"
CROSS_SITE = ("cross-site",)     # what a browser may say of the page that asks (Sec-Fetch-Site) that Practice refuses
# What every answer goes out with: it is never kept, never read as another type than it says, sends no referrer on, and is never framed.
ANSWER_RULES = (("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                ("X-Frame-Options", "DENY"))
DIGITS = re.compile(r"[0-9]+")
MOST_DIGITS = len(str(MAX_BODY))    # a length of more digits than this, its leading zeros aside, is past MAX_BODY


# ---- the refusals at the wall ----------------------------------------------------------------------------------------------------------
def bad_host(port: int) -> ApiError:
    """A request to another address than this server's: its Host is not 127.0.0.1 or localhost at the port."""
    return ApiError(403, "bad_host", "This address is not allowed. Open http://127.0.0.1:%d instead." % port)


def bad_request() -> ApiError:
    """An address this server cannot read: not a path, or a field of it that is not what the endpoint takes."""
    return ApiError(400, "bad_request", "The request address is not one this server understands.")


def bad_origin() -> ApiError:
    """A change, or a request for the token, sent from a page of another site."""
    return ApiError(403, "bad_origin", "This request came from another site, so it was refused.")


def bad_token() -> ApiError:
    """A change without this launch's session token, or with another."""
    return ApiError(403, "bad_token", "This request has no valid session token. Reload the page and try again.")


def bad_content_type() -> ApiError:
    """A change whose body is not sent as application/json."""
    return ApiError(400, "bad_content_type", "Send the request as application/json.")


def chunked_body() -> ApiError:
    """A body sent in chunks, with no Content-Length to read it by."""
    return ApiError(400, "bad_body", "Send the request body with a Content-Length.")


def length_not_a_number() -> ApiError:
    """A Content-Length that is not a whole number."""
    return ApiError(400, "bad_body", "The Content-Length is not a number.")


def body_too_big() -> ApiError:
    """A body longer than MAX_BODY."""
    return ApiError(400, "body_too_big", "The request is too big.")


def bad_json() -> ApiError:
    """A body that is not JSON."""
    return ApiError(400, "bad_json", "The request body is not valid JSON.")


def not_found() -> ApiError:
    """An address the server has nothing at."""
    return ApiError(404, "not_found", "There is nothing at this address.")


def method_not_allowed(method: str) -> ApiError:
    """An address the server has, asked with a method it does not answer to."""
    return ApiError(405, "method_not_allowed", "This address does not answer to %s." % method)


def internal() -> ApiError:
    """A bug: its traceback goes to the terminal, never to the page."""
    return ApiError(500, "internal", "The app hit a problem it did not expect. The terminal where it runs has the details.")


# ---- the checks ------------------------------------------------------------------------------------------------------------------------
def check_host(host: Optional[str], hosts: Collection[str], port: int) -> None:
    """403 `bad_host` unless the Host is one of this server's own `hosts` (127.0.0.1:<port> or localhost:<port>), in any case. A page on
    another site that was tricked onto this address by DNS carries that site's name in Host, and is refused here."""
    if (host or "").strip().lower() not in hosts:
        raise bad_host(port)


def check_origin(origin: Optional[str], fetch_site: Optional[str], origins: Collection[str],
                 refused_sites: Collection[str] = CROSS_SITE) -> None:
    """403 `bad_origin` when the request names an Origin other than one of this server's own `origins`, or a browser says the page that
    asks is of a site in `refused_sites` (its Sec-Fetch-Site). A request with no Origin, as a script or curl sends it, passes."""
    if origin is not None and origin.strip().lower() not in origins:
        raise bad_origin()
    if (fetch_site or "").strip().lower() in refused_sites:
        raise bad_origin()


def check_token(supplied: Optional[str], token: str) -> None:
    """403 `bad_token` unless the token a change carries (its X-App-Token) is this launch's, compared in constant time so the time taken
    tells nothing of it."""
    given = (supplied or "").encode("utf-8")
    if not given or not hmac.compare_digest(given, token.encode("utf-8")):
        raise bad_token()


def check_content_type(content_type: Optional[str]) -> None:
    """400 `bad_content_type` unless the body is said to be JSON (application/json, with or without a charset)."""
    if (content_type or "").split(";")[0].strip().lower() != JSON_MEDIA:
        raise bad_content_type()


def body_length(transfer_encoding: Optional[str], content_length: Optional[str], digits_only: bool = False) -> int:
    """How many bytes a change's body is, as its headers declare it: 0 when they declare none. 400 `bad_body` for a body sent in chunks or
    a Content-Length that is not a number, 400 `body_too_big` past MAX_BODY. With `digits_only` a Content-Length is digits and nothing
    else, as h11 holds it; one of more digits than MAX_BODY has is too big, so int() never reads a number of thousands of digits."""
    if transfer_encoding:
        raise chunked_body()
    if not content_length:
        return 0
    if digits_only:
        if not DIGITS.fullmatch(content_length):
            raise length_not_a_number()
        content_length = content_length.lstrip("0") or "0"
        if len(content_length) > MOST_DIGITS:
            raise body_too_big()
    try:
        length = int(content_length)
    except ValueError:
        raise length_not_a_number() from None
    if length < 0 or length > MAX_BODY:
        raise body_too_big()
    return length


def json_body(data: bytes) -> object:
    """The JSON a request body holds, or 400 `bad_json`. A body nested a hundred thousand deep is a body that is not JSON. The one reader of
    JSON is premarket/core/atomic.py (`read_json` for a file, `parse_json` for a text): this only says what a body that is not JSON is."""
    try:
        return parse_json(data.decode("utf-8"))
    except ValueError:      # UnicodeDecodeError is one
        raise bad_json() from None
