"""The places a person may work in, and GET /api/start: which of them run, each with its address.

There are two: Practice (the workshop app) and the App (the desk dashboard). Both servers answer GET /api/start with this code, so the
answer is one. A server that runs alone lists itself, and there is nothing to choose. Started together (`premarket start`), each is told
about the other once both are bound, and both then list the two, Practice first.

The answer needs no token and changes nothing. It holds no token, and an address in it is the one its server is bound to: it is built
from the port and never from a header of the request, so another site cannot make it point somewhere else."""
from __future__ import annotations

from types import MappingProxyType
from typing import Any, Callable, Dict, Mapping, Optional

PRACTICE, APP = "practice", "app"
ORDER = (PRACTICE, APP)      # the order a person is offered the places in
TITLES = MappingProxyType({PRACTICE: "Practice", APP: "App"})
SENTENCES = MappingProxyType({
    PRACTICE: "Learn and try: the eight chapters on the practice morning, the terminal for Claude Code and the code samples.",
    APP: "Work the morning: the markets, what waits for you and the system behind them.",
})


def place_row(name: str, app: Any) -> Dict[str, Any]:
    """One place as GET /api/start lists it. Only the App says a mode, because only the App has two: a copy, or the desk's record."""
    row = {"id": name, "title": TITLES[name], "sentence": SENTENCES[name], "url": "http://127.0.0.1:%d" % app.port}
    if name == APP:
        row["mode"] = app.mode
    return row


class Places:
    """The places that run in one process: each is a name (PRACTICE or APP) and the app that serves it. The apps must be bound to
    their ports already, because an address is built from the port. Raises ValueError for a name that is not a place and for an app
    that has no port yet."""

    def __init__(self, apps: Mapping[str, Any]) -> None:
        unknown = sorted(set(apps) - set(ORDER))
        if unknown:
            raise ValueError("%s is not a place a person may work in." % unknown[0])
        if any(app.port is None for app in apps.values()):
            raise ValueError("A place is listed with the address it is bound to, and this one is not bound yet.")
        self._apps = tuple(apps[name] for name in ORDER if name in apps)
        self._rows = tuple(place_row(name, apps[name]) for name in ORDER if name in apps)

    def answer(self) -> Dict[str, Any]:
        """{"places": [{"id", "title", "sentence", "url", "mode"?}]}: the places that run, Practice first."""
        return {"places": [dict(row) for row in self._rows]}

    def share(self) -> None:
        """Tell every app of these places that it runs beside the others: from now on each answers GET /api/start with all of them."""
        for app in self._apps:
            app.places = self


def places_of(app: Any, own: str) -> Places:
    """The places `app` was told about, or, when it was told nothing, the one place it is: itself."""
    shared: Optional[Places] = app.places
    return Places({own: app}) if shared is None else shared


def start_of(own: str) -> Callable[[Any, Any], Dict[str, Any]]:
    """The endpoint GET /start of the server that serves the place `own`. Both servers register it, each with its own name."""

    def answer(app: Any, request: Any) -> Dict[str, Any]:
        """Answer the request: the places that run."""
        return places_of(app, own).answer()

    return answer
