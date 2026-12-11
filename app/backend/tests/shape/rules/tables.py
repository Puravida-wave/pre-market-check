"""The two tables a person edits, and nothing else here is meant to be edited to make a failure go away.

EXCEPTIONS lists the files that may break a rule, each with its reason, a person and a day. It is empty on purpose. LAYERS names the layer
of every folder and top module of app/backend/desk, which the rules of the layers read: the folder is the layer. A module in no layer
fails, and so does an entry that names nothing that is there."""
from __future__ import annotations

# Files that may break a rule, each as "path: reason" (a reason of at least three words). Empty on purpose: fix the code, or ask for the
# rule to change.
EXCEPTIONS: tuple[str, ...] = ()


# The layers of app/backend/desk, by folder or top module. A folder covers every module under it.
#   seam     sources/: reads and writes files and calls the engine; it answers plain values and knows nothing of HTTP
#   view     views/: builds the answer of one endpoint from what the seam says; it opens no file and speaks no HTTP
#   action   services/: what a person changes, checked, then recorded by the seam; it opens no file and speaks no HTTP
#   http     api/ (the endpoints) and core/ (the wall, the checks, the context and the answers they share); it opens no file itself
#   schema   schemas/: the models of what the App answers and takes
#   command  main.py and __main__.py: the one place that prints, reads the command line and binds
#   app      settings.py, openapi.py and the package itself: what the requests share
LAYERS: dict[str, str] = {
    "sources": "seam",
    "views": "view",
    "services": "action",
    "api": "http", "core": "http",
    "schemas": "schema",
    "main": "command", "__main__": "command",
    "settings": "app", "openapi": "app", "__init__": "app",
}


def layer_of(name: str) -> str | None:
    """The layer of a module of desk by its dotted name in the package (`views.morning`), or None when it is in none."""
    parts = name.split(".")
    for end in range(len(parts), 0, -1):
        if ".".join(parts[:end]) in LAYERS:
            return LAYERS[".".join(parts[:end])]
    return None
