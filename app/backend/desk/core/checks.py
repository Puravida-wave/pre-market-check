"""What a request must carry beyond the Host, as FastAPI dependencies: the checks of Practice's wall (premarket/practice/wall.py), which
both servers stand behind, with the App's two differences named where they are passed.

A change (every endpoint that is not a GET) takes its body as `body: ChangeBody`, and so passes, in this order of cheapness: the Origin
(none, or this server's own; and no browser saying the page is of another site, or of the same site: REFUSED_SITES), the per-launch token
in X-App-Token (compared in constant time), a JSON content type, and then the body: a Content-Length of digits and nothing else, as the
App's parser (h11) holds it, at most 1 MiB, valid JSON. A change never declares a Pydantic body: its body is read here, after the checks,
and the endpoint judges it.

GET /api/session gives the token to a page of this server only, so it takes `dependencies=[Depends(same_origin)]`."""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from premarket.practice.wall import TOKEN_HEADER, body_length, check_content_type, check_origin, check_token, json_body

from desk.core.context import Context, DeskContext

# Practice refuses a page a browser says is of another site (premarket/practice/wall.py CROSS_SITE). The App refuses one of the same site
# too: a page on another port of this machine is the same site, and no more welcome.
REFUSED_SITES = ("cross-site", "same-site")


def from_this_site(request: Request, context: DeskContext) -> None:
    """403 `bad_origin` for a request a page of another site sent, or one of the same site: the wall's check, with the App's sites."""
    check_origin(request.headers.get("origin"), request.headers.get("sec-fetch-site"), context.origins, refused_sites=REFUSED_SITES)


async def read_body(request: Request) -> object:
    """The JSON a change sent, or None when it sent no body. Its Content-Length is read as h11 holds it, digits and nothing else
    (`digits_only`): int() would also read "+5", "5_0" and " 5", so the App and its parser could disagree on where a body ends."""
    if not body_length(request.headers.get("transfer-encoding"), request.headers.get("content-length"), digits_only=True):
        return None
    return json_body(await request.body())


async def same_origin(request: Request, context: Context) -> None:
    """The dependency of GET /api/session: a page of this server, or no page at all, may ask."""
    from_this_site(request, context)


async def change_body(request: Request, context: Context) -> object:
    """The dependency of every change: the checks, then the body."""
    from_this_site(request, context)
    check_token(request.headers.get(TOKEN_HEADER), context.token)
    check_content_type(request.headers.get("content-type"))
    return await read_body(request)


ChangeBody = Annotated[object, Depends(change_body)]
