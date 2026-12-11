"""The rules of the App's layers: the seam alone touches a file, a view and an action speak no HTTP, the seam knows no request and nothing
of a server, a schema is only models, one module starts processes, and only the command prints. And the engine imports nothing of the App.

An import under `if TYPE_CHECKING:` names a type and runs nothing, so the rules of what a layer imports read the imports that run."""
from __future__ import annotations

import ast

from shape.rules.proving import ACTION, APP, COMMAND, HTTP, SCHEMA, SEAM, VIEW, Proof
from shape.rules.reading import APP as THE_APP
from shape.rules.reading import Found, Module, Rule, calls_of, dotted, functions_of, import_aliases, run_time_imports
from shape.rules.tables import layer_of

HTTP_LIBRARIES = ("http", "socketserver", "fastapi", "starlette", "uvicorn", "h11")
# Practice's HTTP layer: its handler, its routes, its static files and its wall (the checks and the answer rules both servers stand behind).
PRACTICES_HTTP = ("premarket.practice.handler", "premarket.practice.routes", "premarket.practice.static", "premarket.practice.wall")
REQUEST_BODY_NAMES = ("body", "payload", "request")

# What only the seam touches a file with, to read it and to write it. A layer that is not the seam imports none of these modules and calls
# nothing of these names.
FILE_MODULES = ("os", "shutil", "pathlib", "tempfile", "subprocess")
FILE_CALLS = ("open", "read_text", "read_bytes", "exists", "is_file", "is_dir", "iterdir", "glob", "rglob", "stat",
              "unlink", "mkdir", "rename", "replace", "touch", "rmtree")   # `write_*` too. Building a path touches no file.
# What the seam never imports: a server (Practice's, or the App's endpoints and wall) or a layer above it.
ABOVE_THE_SEAM = ("premarket.practice", "desk.api", "desk.core", "desk.views", "desk.services")
IMPORT_CALLS = ("importlib.import_module", "__import__", "builtins.__import__")   # the calls that import by a name
NO_FILES_IN = ("http", "view", "action", "schema", "app")
MAY_IMPORT = {"app": ("pathlib",)}   # the app is where the root folder comes in and where it names its own dist: a path travels there
THE_PROCESS_STARTER = "sources.processes"
PROCESS_MODULES = ("subprocess", "multiprocessing")
PROCESS_CALLS = ("os.fork", "os.forkpty", "os.posix_spawn", "os.posix_spawnp")
PROCESS_CALL_STARTS = ("os.exec", "os.spawn")
THE_SCHEMAS = "desk.schemas"


def under(name: str, roots: tuple[str, ...]) -> bool:
    """Whether a dotted name is one of `roots` or lies under one (premarket.server_tools is not under premarket.practice)."""
    return any(name == root or name.startswith(root + ".") for root in roots)


def is_http(name: str) -> bool:
    """Whether an import reaches HTTP: an HTTP library, Practice's HTTP layer, or a module of the App's http layer (api/, core/)."""
    inside = name.removeprefix(THE_APP + ".") if name.startswith(THE_APP + ".") else None
    return name.split(".")[0] in HTTP_LIBRARIES or under(name, PRACTICES_HTTP) or (inside is not None and layer_of(inside) == "http")


def unnamed_layer(module: Module) -> list[Found]:
    return [(1, f"module `{module.name}` is in no layer")] if module.layer is None else []


def file_module(name: str) -> str | None:
    """The module of the files this import reaches (`os` for `os.path`, `premarket.core.atomic` for `premarket.core.atomic.write_json`),
    or None."""
    if under(name, ("premarket.core.atomic",)):
        return "premarket.core.atomic"
    return name.split(".")[0] if name.split(".")[0] in FILE_MODULES else None


def file_call(call: ast.Call) -> str | None:
    """The name of a call that touches a file (`unlink` in `path.unlink()`, `write_json` in `atomic.write_json(...)`), or None. A string's
    `.replace` is not one."""
    func = call.func
    name = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""
    if isinstance(func, ast.Attribute) and isinstance(func.value, (ast.Constant, ast.JoinedStr)):
        return None
    return name if name in FILE_CALLS or name.startswith("write_") else None


def touches_a_file(module: Module) -> list[Found]:
    if module.layer not in NO_FILES_IN:
        return []
    allowed = MAY_IMPORT.get(module.layer or "", ())
    imports = {(line, f"imports {reached}") for line, name in run_time_imports(module) for reached in [file_module(name)]
               if reached and reached not in allowed}
    calls = {(call.lineno, f"calls {named}") for call in ast.walk(module.tree) if isinstance(call, ast.Call)
             for named in [file_call(call)] if named}
    return sorted(imports | calls)


def named_in_a_call(call: ast.Call) -> str | None:
    """The module an import call names when it is a plain absolute string, or None when it names it in any other way (a variable, a
    relative name)."""
    given = call.args[:1] or [keyword.value for keyword in call.keywords if keyword.arg == "name"]
    name = given[0].value if given and isinstance(given[0], ast.Constant) and isinstance(given[0].value, str) else None
    return None if name is None or name.startswith(".") else name


def imports_by_a_call(module: Module, roots: tuple[str, ...]) -> list[Found]:
    """The calls that import one of `roots` (or anything under one) by its name, and those whose name this rule cannot read."""
    found: list[Found] = []
    for call, name in calls_of(module):
        if name in IMPORT_CALLS:
            named = named_in_a_call(call)
            if named is None:
                found.append((call.lineno, "imports by a name this rule cannot read"))
            elif under(named, roots):
                found.append((call.lineno, f"imports {named}"))
    return found


def shortest_by_line(reached: list[tuple[int, str]]) -> list[Found]:
    """One finding for each line, naming the shortest of the names that line reaches: `from desk.core import wall` is desk.core."""
    shortest: dict[int, str] = {}
    for line, name in reached:
        shortest[line] = min(name, shortest.get(line, name), key=len)
    return [(line, f"imports {name}") for line, name in shortest.items()]


def imports_of(module: Module, roots: tuple[str, ...]) -> list[Found]:
    """Each line that imports one of `roots` or a module under it at run time, and each call that imports one by its name."""
    reached = [(line, name) for line, name in run_time_imports(module) if under(name, roots)]
    return sorted(shortest_by_line(reached) + imports_by_a_call(module, roots))


def seam_imports_a_server(module: Module) -> list[Found]:
    return imports_of(module, ABOVE_THE_SEAM) if module.layer == "seam" else []


def view_speaks_http(module: Module) -> list[Found]:
    if module.layer not in ("view", "action"):
        return []
    return sorted(shortest_by_line([(line, name) for line, name in run_time_imports(module) if is_http(name)]))


def seam_knows_http(module: Module) -> list[Found]:
    if module.layer != "seam":
        return []
    found = shortest_by_line([(line, name) for line, name in run_time_imports(module) if is_http(name)])
    found += [(n.lineno, "imports ApiError") for n in ast.walk(module.tree)
              if isinstance(n, ast.ImportFrom) and any(a.name == "ApiError" for a in n.names)]
    found += [(n.lineno, "raises ApiError") for n in ast.walk(module.tree)
              if isinstance(n, ast.Raise) and n.exc is not None and "ApiError" in ast.dump(n.exc)]
    return sorted(found)


def seam_takes_a_request(module: Module) -> list[Found]:
    if module.layer != "seam":
        return []
    return [(fn.lineno, f"{fn.name} takes `{arg.arg}`") for fn in functions_of(module) for arg in fn.args.args + fn.args.kwonlyargs
            if arg.arg in REQUEST_BODY_NAMES]


def reaches_out_of_the_schemas(name: str) -> bool:
    """Whether a schema's import is not a model's: HTTP, the engine, or a module of desk outside schemas/."""
    return is_http(name) or under(name, ("premarket",)) or (under(name, (THE_APP,)) and not under(name, (THE_SCHEMAS,)))


def schema_reaches_out(module: Module) -> list[Found]:
    if module.layer != "schema":
        return []
    return sorted(shortest_by_line([(line, name) for line, name in run_time_imports(module) if reaches_out_of_the_schemas(name)]))


def starts_processes(module: Module) -> list[Found]:
    if module.name == THE_PROCESS_STARTER:
        return []
    found = imports_of(module, PROCESS_MODULES)
    found += [(call.lineno, f"calls {name}") for call, name in calls_of(module)
              if name in PROCESS_CALLS or name.startswith(PROCESS_CALL_STARTS)]
    return sorted(found)


def imports_the_app(module: Module) -> list[Found]:
    """Every import of desk in a module of the engine, by an absolute name or by an import call. A relative import stays in premarket."""
    found = [(node.lineno, f"imports {alias.name}") for node in ast.walk(module.tree) if isinstance(node, ast.Import)
             for alias in node.names if under(alias.name, (THE_APP,))]
    found += [(node.lineno, f"imports {node.module}") for node in ast.walk(module.tree)
              if isinstance(node, ast.ImportFrom) and not node.level and node.module and under(node.module, (THE_APP,))]
    named = [(call.lineno, named_in_a_call(call)) for call, name in calls_of(module) if name in IMPORT_CALLS]
    found += [(line, f"imports {name}") for line, name in named if name is not None and under(name, (THE_APP,))]
    return sorted(found)


def prints_or_reads_arguments(module: Module) -> list[Found]:
    if module.layer == "command":
        return []
    aliases = import_aliases(module.tree)
    found = [(call.lineno, "calls print") for call, name in calls_of(module) if name == "print"]
    found += [(n.lineno, "reads sys.argv") for n in ast.walk(module.tree)
              if isinstance(n, ast.Attribute) and n.attr == "argv" and aliases.get(dotted(n.value)) == "sys"]
    return found


SAY_WHICH_LAYER = Rule("Every module of desk is in a layer: a folder of LAYERS in app/backend/tests/shape/rules/tables.py (sources/, "
                       "views/, services/, api/, core/, schemas/) or a top module it names. A new folder is added there, with its layer.",
                       unnamed_layer)
THE_SEAM_ALONE_TOUCHES_A_FILE = Rule(
    "The seam alone touches a file, to read it and to write it: an endpoint, the core, a view, an action, a schema or the app imports "
    "none of os, shutil, tempfile, subprocess or premarket.core.atomic (and not pathlib either but in the app, where the root folder "
    "and its "
    "dist come in as a path), and calls nothing named open, read_text, read_bytes, exists, is_file, is_dir, iterdir, glob, rglob, stat, "
    "write_*, unlink, mkdir, rename, replace, touch or rmtree. A path is built and named there, never opened.", touches_a_file)
A_VIEW_NEVER_SPEAKS_HTTP = Rule("A view or an action never speaks HTTP: it imports no http, socketserver, fastapi, starlette, uvicorn or "
                                "h11, no module of the http layer (api/, core/), and none of Practice's (premarket.practice.handler, "
                                "routes, static and wall).", view_speaks_http)
THE_SEAM_KNOWS_NO_HTTP = Rule("The seam knows nothing of HTTP: no import of http, socketserver, fastapi, starlette, uvicorn, h11, the "
                              "http layer or Practice's (premarket.practice.handler, routes, static and wall), and it never imports or "
                              "raises ApiError.", seam_knows_http)
THE_SEAM_IMPORTS_NOTHING_OF_THE_SERVER = Rule(
    "The seam imports nothing of a server or of a layer above it: no module of sources/ imports premarket.practice, desk.api, desk.core, "
    "desk.views or desk.services, or anything under them, in any form of import (import, from-import, relative import, "
    "importlib.import_module or __import__).", seam_imports_a_server)
THE_SEAM_TAKES_NO_REQUEST = Rule("The seam takes plain values, never a request body: no parameter called body, payload or request.",
                                 seam_takes_a_request)
A_SCHEMA_IS_ONLY_MODELS = Rule("A schema is only models: a module of schemas/ imports pydantic, typing, the standard library and other "
                               "schemas, and nothing of HTTP (http, fastapi, starlette, uvicorn, h11), of the engine or of another "
                               "layer of desk.", schema_reaches_out)
ONE_MODULE_STARTS_PROCESSES = Rule("One module starts processes, sources/processes.py: no other module of desk imports subprocess or "
                                   "multiprocessing, or calls os.fork, os.exec*, os.spawn* or os.posix_spawn.", starts_processes)
ONLY_THE_COMMAND_PRINTS = Rule("Only the command layer (main.py, __main__.py) prints or reads sys.argv.", prints_or_reads_arguments)
THE_ENGINE_IMPORTS_NOTHING_OF_THE_APP = Rule("The engine never imports the App: no module of premarket/ imports desk, by any name or by an "
                                             "import call. The App is built over the engine, never the other way.", imports_the_app)

ROOT_AS_A_PATH = "from pathlib import Path\nROOT = Path('x') / 'dist'\n"
READS = ("read_text", "read_bytes", "exists", "is_file", "is_dir", "iterdir", "glob", "rglob", "stat")
PATH_BUILT = "from pathlib import Path\nHERE = Path(__file__).resolve().parent\nDIST = HERE / 'dist'\nname = DIST.name\n"
CONTEXT_FOR_TYPES = "from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    from desk.core.context import DeskApp\n"
PATH_FOR_TYPES = "from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    from pathlib import Path\n"
A_SEAM_MODULE = {"layer": "seam", "name": "sources.days"}
A_VIEW_MODULE = {"layer": "view", "name": "views.morning"}
A_SCHEMA_MODULE = {"layer": "schema", "name": "schemas.morning"}
STARTER, ELSEWHERE = {"name": THE_PROCESS_STARTER}, {"name": "sources.terminal"}
NOTHING = "def f():\n    return 1\n"
STEM = "def f(p):\n    return p.stem\n"
SERVER_DAYS = "from premarket.practice.days import day_names\n"
IMPORTED = "import importlib\nx = importlib.import_module(%s)\n"
SERVER_RULE = THE_SEAM_IMPORTS_NOTHING_OF_THE_SERVER

FILE_PROOFS = (
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, "def f(p):\n    p.write_text('x')\n", "def f(p):\n    p.write_text('x')\n", 2, SEAM, HTTP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, "import json\nx = json.dumps({})\n", "def f():\n    return open('a')\n", 2, VIEW),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, "import json\nx = json.dumps({})\n", "from shutil import copy\ncopy('a', 'b')\n", 1, ACTION),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, "import os\nos.replace('a', 'b')\n", "import os as o\no.remove('a')\n", 1, SEAM, HTTP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, "import os\nos.replace('a', 'b')\n", "import os.path\n", 1, SEAM, VIEW),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, "import json\n", "from pathlib import Path\n", 1, VIEW),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, "import json\n", "from pathlib import Path\n", 1, SCHEMA),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, "import json\n", "import tempfile\n", 1, HTTP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, "import json\n", "import subprocess\n", 1, APP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, "import json\n", "from premarket.core import atomic\n", 1, ACTION),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, "import json\n", "from premarket.core.atomic import write_json\n", 1, HTTP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, "def f(p):\n    return 'a-b'.replace('-', ' ')\n", "def f(p):\n    p.unlink()\n", 2, VIEW),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, STEM, "def f(p):\n    p.parent.mkdir(parents=True)\n", 2, HTTP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, STEM, "def f(p, q):\n    p.rename(q)\n", 2, ACTION),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, STEM, "def f(p, q):\n    p.replace(q)\n", 2, VIEW),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, STEM, "def f(p):\n    p.touch()\n", 2, APP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, STEM, "def f(save, p):\n    save.write_note(p)\n", 2, HTTP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, PATH_FOR_TYPES, "from pathlib import Path\n", 1, VIEW),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, ROOT_AS_A_PATH, ROOT_AS_A_PATH, 1, APP, VIEW),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, ROOT_AS_A_PATH, ROOT_AS_A_PATH, 1, APP, HTTP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, "import pathlib\nROOT = pathlib.Path('x')\n", "import pathlib\nROOT = pathlib.Path('x')\n", 1,
          APP, ACTION),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, ROOT_AS_A_PATH, "import os\n" + ROOT_AS_A_PATH, 1, APP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, ROOT_AS_A_PATH, ROOT_AS_A_PATH + "import shutil\n", 3, APP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, ROOT_AS_A_PATH, ROOT_AS_A_PATH + "import tempfile\n", 3, APP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, ROOT_AS_A_PATH, ROOT_AS_A_PATH + "from premarket.core.atomic import write_json\n", 3, APP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, ROOT_AS_A_PATH, ROOT_AS_A_PATH + "ROOT.write_text('x')\n", 3, APP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, ROOT_AS_A_PATH, ROOT_AS_A_PATH + "ROOT.mkdir()\n", 3, APP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, ROOT_AS_A_PATH, ROOT_AS_A_PATH + "open(ROOT)\n", 3, APP),
    Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, PATH_BUILT, PATH_BUILT + "DIST.exists()\n", 5, APP),
    *(Proof(THE_SEAM_ALONE_TOUCHES_A_FILE, STEM, f"def f(p):\n    return p.{name}()\n", 2, layer)
      for name in READS for layer in (HTTP, VIEW, ACTION, SCHEMA, APP)),
)

HTTP_PROOFS = (
    Proof(A_VIEW_NEVER_SPEAKS_HTTP, "import http.server\n", "from desk.sources import days\nimport http.server\n", 2, HTTP, VIEW),
    Proof(A_VIEW_NEVER_SPEAKS_HTTP, "from desk.sources import days\n", "from desk.api import morning\n", 1, A_VIEW_MODULE),
    Proof(A_VIEW_NEVER_SPEAKS_HTTP, "from ..sources import days\n", "from ..core.wall import CSP\n", 1, A_VIEW_MODULE),
    Proof(A_VIEW_NEVER_SPEAKS_HTTP, "from . import pieces\n", "from .. import api\n", 1, A_VIEW_MODULE),
    Proof(A_VIEW_NEVER_SPEAKS_HTTP, "from desk.schemas.common import Problem\n", "from fastapi import HTTPException\n", 1, ACTION),
    Proof(A_VIEW_NEVER_SPEAKS_HTTP, "from pydantic import BaseModel\n", "from starlette.responses import Response\n", 1, VIEW),
    Proof(A_VIEW_NEVER_SPEAKS_HTTP, "import json\n", "import uvicorn\n", 1, ACTION),
    Proof(A_VIEW_NEVER_SPEAKS_HTTP, "import json\n", "from premarket.practice import routes\n", 1, VIEW),
    Proof(A_VIEW_NEVER_SPEAKS_HTTP, "from premarket.practice.activity import told\n", "from premarket.practice.wall import ANSWER_RULES\n",
          1, VIEW),
    Proof(A_VIEW_NEVER_SPEAKS_HTTP, "import json\n", "import json\nfrom premarket.practice import wall\n", 2, ACTION),
    Proof(A_VIEW_NEVER_SPEAKS_HTTP, "import json\n", "import premarket.practice.wall as shared\n", 1, VIEW),
    Proof(A_VIEW_NEVER_SPEAKS_HTTP, CONTEXT_FOR_TYPES, "from desk.core.context import DeskApp\n", 1, VIEW),
    Proof(THE_SEAM_KNOWS_NO_HTTP, "from premarket.core.atomic import write_json\n", "from premarket.practice.common import ApiError\n",
          1, SEAM),
    Proof(THE_SEAM_KNOWS_NO_HTTP, "def f():\n    raise ValueError('x')\n", "def f():\n    raise ApiError(404, 'x')\n", 2, SEAM),
    Proof(THE_SEAM_KNOWS_NO_HTTP, "import json\n", "import http.server\n", 1, SEAM),
    Proof(THE_SEAM_KNOWS_NO_HTTP, "import json\n", "from premarket.practice.wall import check_host\n", 1, SEAM),
    Proof(THE_SEAM_KNOWS_NO_HTTP, "import json\n", "from fastapi import status\n", 1, SEAM),
    Proof(THE_SEAM_KNOWS_NO_HTTP, "from . import files\n", "from ..core import errors\n", 1, A_SEAM_MODULE),
    Proof(THE_SEAM_TAKES_NO_REQUEST, "def save(self, name, value):\n    pass\n", "def save(self, body):\n    pass\n", 1, SEAM),
    Proof(ONLY_THE_COMMAND_PRINTS, "print('x')\nimport sys\nx = sys.argv\n", "x = 1\nprint('x')\n", 2, COMMAND, VIEW),
    Proof(ONLY_THE_COMMAND_PRINTS, "import sys\nx = sys.stdout\n", "import sys\nx = sys.argv[1:]\n", 2, HTTP),
)

SEAM_PROOFS = (
    Proof(SERVER_RULE, "from premarket.core.atomic import write_json\n", SERVER_DAYS, 1, SEAM),
    Proof(SERVER_RULE, "import json\n", "import json\nimport premarket.practice.days\n", 2, SEAM),
    Proof(SERVER_RULE, "import premarket.core.atomic as a\n", "import premarket.practice.days as d\n", 1, SEAM),
    Proof(SERVER_RULE, "from premarket.core import atomic\n", "from premarket import practice as server\n", 1, SEAM),
    Proof(SERVER_RULE, "from premarket.core import atomic as a\n", "from premarket import practice as s\n", 1, SEAM),
    Proof(SERVER_RULE, "from premarket.core import atomic\n", "from premarket.practice import *\n", 1, SEAM),
    Proof(SERVER_RULE, "import premarket.servers\nfrom premarket.server_tools import x\n", "import premarket.practice\n", 1, SEAM),
    Proof(SERVER_RULE, "from desk.sources import files\n", "from desk.views import morning\n", 1, SEAM),
    Proof(SERVER_RULE, "from desk.schemas.common import Problem\n", "import desk.services.notes\n", 1, SEAM),
    Proof(SERVER_RULE, "from desk import settings\n", "from desk import api\n", 1, SEAM),
    Proof(SERVER_RULE, "from .core import x\n", "from ..core import context\n", 1, A_SEAM_MODULE),
    Proof(SERVER_RULE, "from . import files\n", "from ..services.notes import save\n", 1, A_SEAM_MODULE),
    Proof(SERVER_RULE, CONTEXT_FOR_TYPES, "from desk.core.context import DeskApp\n", 1, SEAM),
    Proof(SERVER_RULE, NOTHING, "def f():\n    from premarket.practice.days import day_names\n    return day_names\n", 2, SEAM),
    Proof(SERVER_RULE, "try:\n    import json\nexcept ImportError:\n    json = None\n",
          "try:\n    import json\nexcept ImportError:\n    import premarket.practice.days\n", 4, SEAM),
    Proof(SERVER_RULE, IMPORTED % "'json'", IMPORTED % "'premarket.practice.days'", 2, SEAM),
    Proof(SERVER_RULE, IMPORTED % "'json'", IMPORTED % "'desk.api.morning'", 2, SEAM),
    Proof(SERVER_RULE, "x = __import__('json')\n", "x = __import__('premarket.practice.days')\n", 1, SEAM),
    Proof(SERVER_RULE, "from importlib import import_module as load\nx = load('json')\n",
          "from importlib import import_module as load\nx = load(name='premarket.practice.days')\n", 2, SEAM),
    Proof(SERVER_RULE, IMPORTED % "'json'", IMPORTED % "name", 2, SEAM),
    Proof(SERVER_RULE, IMPORTED % "'json'", IMPORTED % "'.days', 'premarket.practice'", 2, SEAM),
    Proof(SERVER_RULE, SERVER_DAYS, SERVER_DAYS, 1, VIEW, SEAM),
    Proof(SERVER_RULE, SERVER_DAYS, SERVER_DAYS, 1, HTTP, SEAM),
    Proof(SERVER_RULE, SERVER_DAYS, SERVER_DAYS, 1, APP, SEAM),
)

SCHEMA_PROOFS = (
    Proof(A_SCHEMA_IS_ONLY_MODELS, "from pydantic import with_config\nfrom typing import Literal\n", "from fastapi import Body\n", 1,
          SCHEMA),
    Proof(A_SCHEMA_IS_ONLY_MODELS, "from typing_extensions import TypedDict\nimport re\n", "from starlette.routing import BaseRoute\n", 1,
          SCHEMA),
    Proof(A_SCHEMA_IS_ONLY_MODELS, "from desk.schemas.common import STRICT\n", "from desk.views.morning import answer\n", 1, SCHEMA),
    Proof(A_SCHEMA_IS_ONLY_MODELS, "from .common import STRICT\n", "from ..core.errors import ApiError\n", 1, A_SCHEMA_MODULE),
    Proof(A_SCHEMA_IS_ONLY_MODELS, "from desk.schemas import common\n", "from desk import settings\n", 1, SCHEMA),
    Proof(A_SCHEMA_IS_ONLY_MODELS, "from dataclasses import dataclass\n", "from premarket.core.atomic import write_json\n", 1, SCHEMA),
    Proof(A_SCHEMA_IS_ONLY_MODELS, "from fastapi import Body\n", "from fastapi import Body\n", 1, HTTP, SCHEMA),
    Proof(ONE_MODULE_STARTS_PROCESSES, "import subprocess\n", "import subprocess\n", 1, STARTER, ELSEWHERE),
    Proof(ONE_MODULE_STARTS_PROCESSES, NOTHING, "from subprocess import run\n", 1, ELSEWHERE),
    Proof(ONE_MODULE_STARTS_PROCESSES, NOTHING, "import multiprocessing\n", 1, ELSEWHERE),
    Proof(ONE_MODULE_STARTS_PROCESSES, "import os\nx = os.getpid()\n", "import os\npid = os.fork()\n", 2, ELSEWHERE),
    Proof(ONE_MODULE_STARTS_PROCESSES, "import os\nx = os.getpid()\n", "import os\nos.execv('a', ['a'])\n", 2, ELSEWHERE),
    Proof(ONE_MODULE_STARTS_PROCESSES, "import os\nx = os.getpid()\n", "from os import posix_spawn\nposix_spawn('a', ['a'], {})\n", 2,
          ELSEWHERE),
    Proof(ONE_MODULE_STARTS_PROCESSES, IMPORTED % "'json'", IMPORTED % "'subprocess'", 2, ELSEWHERE),
    Proof(ONE_MODULE_STARTS_PROCESSES, "from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    import subprocess\n",
          "import subprocess\n", 1, ELSEWHERE),
)

ENGINE = THE_ENGINE_IMPORTS_NOTHING_OF_THE_APP
ENGINE_PROOFS = (
    Proof(ENGINE, "from premarket.core import atomic\nimport desktop\nfrom . import desk\n", "from desk.sources import days\n", 1),
    Proof(ENGINE, "import json\n", "import json\nimport desk\n", 2),
    Proof(ENGINE, "from .desk import x\n", "import desk.main as m\n", 1),
    Proof(ENGINE, NOTHING, "def f():\n    from desk import main\n    return main\n", 2),
    Proof(ENGINE, IMPORTED % "'deskbound'", IMPORTED % "'desk.main'", 2),
)

PROOFS = (Proof(SAY_WHICH_LAYER, "x = 1\n", "x = 1\n", 1, VIEW, {}), *FILE_PROOFS, *HTTP_PROOFS, *SEAM_PROOFS, *SCHEMA_PROOFS,
          *ENGINE_PROOFS)
