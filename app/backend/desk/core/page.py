"""The page and the files of its bundle, answered as the engine's server answers them (premarket/practice/static.py, imported): the page is
at `/` with this launch's token in exactly one <meta name="app-token"> tag, a file of the bundle is served at its own exact path, and
every other path is "Not found." Nothing outside the bundle's folder is ever read."""
from __future__ import annotations

from typing import TYPE_CHECKING

from anyio import to_thread
from fastapi import Response
from premarket.practice import static
from premarket.practice.wall import method_not_allowed

if TYPE_CHECKING:
    from desk.core.context import DeskContext

READS = ("GET", "HEAD")
NOT_BUILT = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pre-market desk</title>
</head>
<body>
<h1>Pre-market desk</h1>
<p>The screens of the App have not been built yet.</p>
<p>To build them, open a terminal in app/frontend, run <code>npm install</code>, then run <code>npm run build</code>.
The result goes to app/frontend/dist, and this page then shows the App.</p>
<p>The server works without the screens. Try <a href="/api/meta">/api/meta</a>. The endpoints are listed in docs/dashboard/contract.md.</p>
</body>
</html>
"""


async def page_answer(context: DeskContext, method: str, path: str) -> Response:
    """The answer to a read of a path that is not /api: the page, a file of the bundle, or "Not found." A change is refused (405). The
    files are read in a worker thread, so a slow disk never holds the other requests up."""
    if method not in READS:
        raise method_not_allowed(method)
    status, kind, body, _ = await to_thread.run_sync(static.answer, context, path, NOT_BUILT)
    # A HEAD gets the headers of the GET, its Content-Length included, and no body.
    return Response(b"" if method == "HEAD" else body, status_code=status, media_type=kind, headers={"Content-Length": str(len(body))})
