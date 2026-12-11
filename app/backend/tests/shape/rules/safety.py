"""The safety rules: no shell and no code from a string, a token made by `secrets`, and no network but where the App binds."""
from __future__ import annotations

import ast
import re

from shape.rules.proving import Proof
from shape.rules.reading import Found, Module, Rule, calls_of, imported_names

# What no module runs a string with, makes a secret from, or reaches a network with, outside the one that binds the App.
RUNS_A_STRING = ("os.system", "os.popen", "subprocess.getoutput", "subprocess.getstatusoutput", "eval", "exec")
SECRET_NAMES = re.compile(r"token|nonce|secret", re.IGNORECASE)
NOT_FOR_SECRETS = ("random", "uuid", "time", "hashlib", "os.urandom")
NETWORK_MODULES = ("urllib.request", "http.client", "socket", "smtplib", "ftplib")

THE_MODULE_THAT_BINDS = "main"   # desk/main.py: the command that binds the App's socket and hands it to uvicorn


def runs_a_string(module: Module) -> list[Found]:
    found: list[Found] = []
    for call, name in calls_of(module):
        if name in RUNS_A_STRING:
            found.append((call.lineno, f"calls {name}"))
        found += [(call.lineno, "shell is not False") for keyword in call.keywords
                  if keyword.arg == "shell" and not (isinstance(keyword.value, ast.Constant) and keyword.value.value is False)]
    return sorted(found)


def family_of(name: str, family: tuple[str, ...]) -> str | None:
    """The member of the family a dotted name is, or is inside: `os.urandom` is `os.urandom`, and `socket.socket` is in `socket`."""
    return next((member for member in family if name == member or name.startswith(member + ".")), None)


def stored_names(node: ast.AST) -> list[str]:
    """The names a statement that assigns stores to: `token` in `token = ...` and in `self.token = ...`."""
    targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
    return [target.attr if isinstance(target, ast.Attribute) else target.id for target in targets
            if isinstance(target, (ast.Attribute, ast.Name))]


def secret_made_by_chance(module: Module) -> list[Found]:
    called = {id(call): name for call, name in calls_of(module)}
    found = {(line, f"imports {member}") for line, name in imported_names(module) for member in [family_of(name, ("random",))] if member}
    for node in ast.walk(module.tree):
        value = getattr(node, "value", None)
        if value is None or not any(SECRET_NAMES.search(name) for name in stored_names(node)):
            continue
        found |= {(call.lineno, f"{stored_names(node)[0]} made by {called[id(call)]}") for call in ast.walk(value)
                  if isinstance(call, ast.Call) and family_of(called[id(call)], NOT_FOR_SECRETS)}
    return sorted(found)


def reaches_a_network(module: Module) -> list[Found]:
    if module.name == THE_MODULE_THAT_BINDS:
        return []
    found = {(line, f"imports {member}") for line, name in imported_names(module)
             for member in [family_of(name, NETWORK_MODULES)] if member}
    loaded = [call for call, name in calls_of(module) if name in ("__import__", "importlib.import_module") and call.args]
    found |= {(call.lineno, f"loads {call.args[0].value}") for call in loaded
              if isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str)
              and family_of(call.args[0].value, NETWORK_MODULES)}
    return sorted(found)


NO_SHELL_NO_EVAL = Rule("No shell and no code from a string: no shell=True, os.system, os.popen, eval or exec; a command is a list of "
                        "words.", runs_a_string)
THE_TOKEN_COMES_FROM_SECRETS = Rule("A token, a nonce or a secret is made by `secrets`: no import of random, and none made by uuid, time, "
                                    "hashlib or os.urandom.", secret_made_by_chance)
NO_NETWORK_BUT_WHERE_THE_APP_BINDS = Rule("Only the module that binds the App (desk/main.py) imports urllib.request, http.client, socket, "
                                          "smtplib or ftplib.", reaches_a_network)

SUBPROCESS = "import subprocess\nsubprocess.run(%s)\n"

PROOFS = (
    Proof(NO_SHELL_NO_EVAL, SUBPROCESS % "['ls'], shell=False", SUBPROCESS % "'ls', shell=True", 2),
    Proof(NO_SHELL_NO_EVAL, SUBPROCESS % "['ls']", SUBPROCESS % "command, shell=flag", 2),
    Proof(NO_SHELL_NO_EVAL, "import os\nx = os.getcwd()\n", "import os\nos.system('ls')\n", 2),
    Proof(NO_SHELL_NO_EVAL, "import os\nx = os.getcwd()\n", "from os import popen as run\nrun('ls')\n", 2),
    Proof(NO_SHELL_NO_EVAL, "x = int('1')\n", "x = eval('1')\n", 1),
    Proof(NO_SHELL_NO_EVAL, "x = int('1')\n", "exec('x = 1')\n", 1),
    Proof(THE_TOKEN_COMES_FROM_SECRETS, "import secrets\ntoken = secrets.token_urlsafe(32)\n", "import uuid\ntoken = uuid.uuid4().hex\n",
          2),
    Proof(THE_TOKEN_COMES_FROM_SECRETS, "import secrets\nself.token = secrets.token_hex(8)\n",
          "import hashlib\nself.nonce = hashlib.sha256(b'x').hexdigest()\n", 2),
    Proof(THE_TOKEN_COMES_FROM_SECRETS, "import time\nstarted = time.time()\n", "import time\nsession_secret = str(time.time())\n", 2),
    Proof(THE_TOKEN_COMES_FROM_SECRETS, "import secrets\n", "import random\n", 1),
    Proof(THE_TOKEN_COMES_FROM_SECRETS, "import secrets\n", "from random import choice\n", 1),
    Proof(NO_NETWORK_BUT_WHERE_THE_APP_BINDS, "import json\nimport uvicorn\n", "import socket\n", 1),
    Proof(NO_NETWORK_BUT_WHERE_THE_APP_BINDS, "import json\n", "from urllib import request\n", 1),
    Proof(NO_NETWORK_BUT_WHERE_THE_APP_BINDS, "import urllib.parse\n", "import urllib.request\n", 1),
    Proof(NO_NETWORK_BUT_WHERE_THE_APP_BINDS, "import http.server\n", "import http.client\n", 1),
    Proof(NO_NETWORK_BUT_WHERE_THE_APP_BINDS, "import socket\n", "import socket\n", 1, {"name": "main"}, {"name": "core.protocol"}),
    Proof(NO_NETWORK_BUT_WHERE_THE_APP_BINDS, "import importlib\nx = importlib.import_module('json')\n",
          "import importlib\nx = importlib.import_module('ftplib')\n", 2),
)
