"""The App's API document, made from the routers and their response models with no launch behind it:

    PYTHONPATH=app/backend python3 -m desk.openapi > app/frontend/openapi/openapi.json

The frontend's `npm run gen:api` writes its TypeScript types from that file. The App answers a field it cannot read with 400 `bad_request`,
so FastAPI's own 422 is taken out of the document."""
from __future__ import annotations

import json
import sys
from typing import Any

from fastapi.openapi.utils import get_openapi

from desk.api import api
from desk.api.described import described
from desk.main import TITLE, VERSION

DESCRIPTION = ("The pre-market desk App's API (docs/dashboard/contract.md). Every refusal is "
               '{"error": {"code", "message"}}. A change carries this launch\'s token in X-App-Token and is sent as application/json.')
FASTAPIS_OWN = ("HTTPValidationError", "ValidationError")


def document() -> dict[str, Any]:
    """The App's OpenAPI document, of its own models and refusals only: no 422 and no model of FastAPI's own validation."""
    found = get_openapi(title=TITLE, version=VERSION, description=DESCRIPTION, routes=described(api.routes))
    for path in found.get("paths", {}).values():
        for operation in path.values():
            operation.get("responses", {}).pop("422", None)
    schemas = found.get("components", {}).get("schemas", {})
    for name in FASTAPIS_OWN:
        schemas.pop(name, None)
    return found


def main() -> int:
    """`python3 -m desk.openapi`: write the document to the standard output."""
    sys.stdout.write(json.dumps(document(), indent=2, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
