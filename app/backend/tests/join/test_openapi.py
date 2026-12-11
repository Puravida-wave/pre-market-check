"""The join, part 4: the API document the page's types are made from (app/frontend/openapi/openapi.json) is the one the App's routers and
response models make today, and the page's types (app/frontend/src/api/schema.d.ts) are the ones that document makes. Each is made again
into the test's own temp folder by the command that writes it, and held to the file in the tree byte for byte, so a model changed without
its document, or a document without its types, fails here and says the command that writes it again. tests/join/conftest.py says what the
other modules of the join hold."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import support

APP = support.REPO_ROOT / "app"
FRONTEND = APP / "frontend"
DOCUMENT_IN_THE_TREE, TYPES_IN_THE_TREE = "app/frontend/openapi/openapi.json", "app/frontend/src/api/schema.d.ts"
DOCUMENT, TYPES = support.REPO_ROOT / DOCUMENT_IN_THE_TREE, support.REPO_ROOT / TYPES_IN_THE_TREE
TYPES_FROM = FRONTEND / "node_modules" / ".bin" / "openapi-typescript"
WRITE_THE_DOCUMENT = "PYTHONPATH=app/backend python3 -m desk.openapi > app/frontend/openapi/openapi.json"
WRITE_THE_TYPES = "cd app/frontend && npm run gen:api"


def the_document_made_now(folder: Path) -> Path:
    """The API document as `python3 -m desk.openapi` writes it from the repo's root, written into `folder`."""
    made = folder / "openapi.json"
    env = {**os.environ, "PYTHONPATH": str(APP / "backend"), "PYTHONDONTWRITEBYTECODE": "1"}
    ran = subprocess.run([sys.executable, "-m", "desk.openapi"], cwd=support.REPO_ROOT, env=env, capture_output=True, check=False)
    assert ran.returncode == 0, ran.stderr.decode("utf-8", "replace")
    made.write_bytes(ran.stdout)
    return made


def the_types_made_now(document: Path, folder: Path) -> Path:
    """The page's types as `npm run gen:api` writes them, made from `document` into `folder`. The tool is the one app/frontend pins."""
    assert TYPES_FROM.is_file(), ("app/frontend/node_modules/.bin/openapi-typescript is not there: run `npm ci` in app/frontend. "
                                  "Tests install nothing.")
    made = folder / "schema.d.ts"
    env = {key: value for key, value in os.environ.items() if key != "NODE_ENV"}
    ran = subprocess.run([str(TYPES_FROM), str(document), "--output", str(made)], cwd=FRONTEND, env=env, capture_output=True, check=False)
    assert ran.returncode == 0, ran.stderr.decode("utf-8", "replace")
    return made


def test_the_api_document_is_the_one_the_apps_models_make(tmp_path: Path) -> None:
    assert the_document_made_now(tmp_path).read_bytes() == DOCUMENT.read_bytes(), (
        f"{DOCUMENT_IN_THE_TREE} is not what the App's models make today. Write it again, then read what changed:\n"
        f"    {WRITE_THE_DOCUMENT}")


def test_the_pages_types_are_the_ones_the_api_document_makes(tmp_path: Path) -> None:
    made = the_types_made_now(the_document_made_now(tmp_path), tmp_path)
    assert made.read_bytes() == TYPES.read_bytes(), (
        f"{TYPES_IN_THE_TREE} is not what the App's API document makes today. Write the document again, then the "
        f"types:\n    {WRITE_THE_DOCUMENT}\n    {WRITE_THE_TYPES}")
