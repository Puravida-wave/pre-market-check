"""The screens: a pre-built static bundle in practice-web/dist/, served as it is.

The page is at `/` and nowhere else, and it gets the session token in a <meta name="app-token"> tag. Its screens are
told apart by what stands after the `#`, which never reaches the server. A file of the bundle is served at its own exact
path. Every other path is not found: the page tells Claude Code its own address, so no path a link could carry may give
the page. Nothing outside dist/ is ever read."""
from __future__ import annotations

import os
import re
from pathlib import Path
from urllib.parse import unquote

# The page may load only from itself. No inline script, no other site, no frame around it: the agent writes some
# of the text the page shows, so the page must not run text as code, and the Approve button must not be framed.
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
       "font-src 'self' data:; connect-src 'self'; worker-src 'self' blob:; object-src 'none'; base-uri 'none'; "
       "form-action 'none'; frame-ancestors 'none'")

TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png",
         ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp",
         ".ico": "image/x-icon", ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf",
         ".map": "application/json; charset=utf-8", ".txt": "text/plain; charset=utf-8",
         ".webmanifest": "application/manifest+json"}

NOT_BUILT = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pre-market agent</title>
</head>
<body>
<h1>Pre-market agent</h1>
<p>The screens have not been built yet.</p>
<p>To build them, open a terminal in practice-web, run <code>npm install</code>, then run <code>npm run build</code>.
The result goes to practice-web/dist, and this page then shows the app.</p>
<p>The server works without the screens. Try <a href="/api/meta">/api/meta</a>. The endpoints are listed in docs/app.md.</p>
</body>
</html>
"""

DOCUMENTS = (".html", ".svg")      # files a browser opens as a page: they go out with the page's rules too
META_TAG = re.compile(r"<meta\b[^>]*>", re.IGNORECASE)
TOKEN_NAME = re.compile(r"""\bname\s*=\s*(["'])app-token\1""", re.IGNORECASE)
HEAD_OPEN = re.compile(r"<head[^>]*>", re.IGNORECASE)


def with_token(html, token):
    """index.html with exactly one <meta name="app-token" content="..."> in it, holding this launch's token. A tag of the token that the
    file has, whatever order its attributes are in and whatever it holds, is filled in; a second one is taken out; with none, one is put
    at the top of the head."""
    tag = '<meta name="app-token" content="%s">' % token
    placed = []

    def only_one(found):
        if not TOKEN_NAME.search(found.group(0)):
            return found.group(0)
        if placed:
            return ""
        placed.append(True)
        return tag

    html = META_TAG.sub(only_one, html)
    if placed:
        return html
    found = HEAD_OPEN.search(html)
    if found:
        return html[:found.end()] + "\n    " + tag + html[found.end():]
    return tag + html


def exact_names(base, segments):
    """True when every segment is the name a folder lists, letter for letter: a disk that ignores letter case must not give a file a
    second address."""
    folder = Path(base)
    for segment in segments:
        try:
            if segment not in os.listdir(str(folder)):
                return False
        except OSError:
            return False
        folder = folder / segment
    return True


def inside(base, target):
    """True when target is a real file inside base, after links are followed."""
    try:
        real_base, real_target = os.path.realpath(base), os.path.realpath(target)
        return real_target.startswith(real_base + os.sep) and os.path.isfile(real_target)
    except (OSError, ValueError):
        return False


def find_file(dist, path):
    """The bundle file a URL path names exactly, or None. Dot files, folder tricks and the page itself never match."""
    decoded = unquote(path)
    if "\x00" in decoded or "\\" in decoded or "//" in decoded or decoded.endswith("/"):
        return None
    segments = [segment for segment in decoded.split("/") if segment]
    if not segments or any(segment in (".", "..") or segment.startswith(".") for segment in segments):
        return None
    target = os.path.join(str(dist), *segments)
    if [segment.lower() for segment in segments] == ["index.html"] or not exact_names(dist, segments) or not inside(dist, target):
        return None
    return Path(target)


def answer(app, path, not_built=NOT_BUILT):
    """(status, content type, bytes, is a page) for a path that is not /api. `not_built` is the page shown while there is no bundle."""
    index = app.dist / "index.html"
    built = index.is_file()
    if path in ("", "/"):
        if not built:
            return 200, TYPES[".html"], not_built.encode("utf-8"), True
        html = with_token(index.read_text(encoding="utf-8"), app.token)
        return 200, TYPES[".html"], html.encode("utf-8"), True
    found = find_file(app.dist, path) if built else None
    if found is None:
        return 404, "text/plain; charset=utf-8", b"Not found.\n", False
    kind = TYPES.get(found.suffix.lower(), "application/octet-stream")
    return 200, kind, found.read_bytes(), found.suffix.lower() in DOCUMENTS
