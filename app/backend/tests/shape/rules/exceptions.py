"""The rules on failure: no bare or blind except, no failure swallowed, no empty answer for a file that is damaged, and who may excuse a
file."""
from __future__ import annotations

import ast
import datetime
import re

from shape.rules.proving import SEAM, SUPPORT, THE_POLLER, VIEW, Proof
from shape.rules.reading import Found, Module, Rule, calls_of, dotted, functions_of, own_nodes
from shape.rules.tables import EXCEPTIONS

BLIND_EXCEPTIONS = ("Exception", "BaseException")
MARK = re.compile(r"#\s*noqa:\s*BLE001\s*-\s*(?P<reason>\S.*?)\s*$")
# An exception ends with who allowed it and when: "path: the reason, by Ada Lovelace on 2026-12-08". Not a team, not an agent, not a date
# that is not one.
ALLOWED_BY = re.compile(r"\bby (?P<who>[A-Z][\w.'-]+(?: [A-Z][\w.'-]+)*) on (?P<date>\d{4}-\d{2}-\d{2})$")
NOT_A_PERSON = ("Team", "Desk", "Everyone", "Someone", "Nobody", "Unknown", "Tbd", "Claude", "Agent", "Assistant", "Bot", "Ai",
                "Me", "Admin")

READER = re.compile(r"^_?(read|load|parse)")


def is_marked(module: Module, line: int) -> bool:
    """Whether the line carries `# noqa: BLE001 - <a reason of three words or more>`."""
    found = MARK.search(module.lines[line - 1])
    return found is not None and len(found.group("reason").split()) >= 3


def handlers_of(module: Module) -> list[ast.ExceptHandler]:
    """Every `except` of a module."""
    return [node for node in ast.walk(module.tree) if isinstance(node, ast.ExceptHandler)]


def is_blind(handler: ast.ExceptHandler) -> bool:
    """Whether an `except` catches Exception or BaseException, alone or in a tuple."""
    caught = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
    return any(dotted(node).split(".")[-1] in BLIND_EXCEPTIONS for node in caught if node is not None)


def raises_it_again(handler: ast.ExceptHandler) -> bool:
    """Whether an `except` raises again what it caught: a bare `raise`, `raise <the caught name>` or `raise ... from <it>`, not in a
    function inside it. It then hides nothing, as ruff's BLE001 reads it, and ruff refuses a `# noqa: BLE001` on it as unused (RUF100)."""
    def is_the_caught(node: ast.expr | None) -> bool:
        return handler.name is not None and isinstance(node, ast.Name) and node.id == handler.name
    return any(node.exc is None or is_the_caught(node.exc) or is_the_caught(node.cause)
               for node in own_nodes(handler) if isinstance(node, ast.Raise))


def is_empty_answer(node: ast.expr | None) -> bool:
    """Nothing, as an answer: None (or no value), [], {}, (), and list(), dict() or tuple() with nothing in them."""
    if node is None or (isinstance(node, ast.Constant) and node.value is None):
        return True
    if isinstance(node, ast.Call):
        return not node.args and not node.keywords and dotted(node.func) in ("list", "dict", "tuple")
    return (isinstance(node, (ast.List, ast.Tuple)) and not node.elts) or (isinstance(node, ast.Dict) and not node.keys)


def is_reader(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """A function named read*, load* or parse*, or whose docstring's first sentence says it reads."""
    doc = ast.get_docstring(fn) or ""
    return bool(READER.match(fn.name)) or bool(re.search(r"\bread", doc.split(".")[0], re.IGNORECASE))


def bare_except(module: Module) -> list[Found]:
    return [(h.lineno, "except:") for h in handlers_of(module) if h.type is None]


def blind_except(module: Module) -> list[Found]:
    handlers = [(h.lineno, module.lines[h.lineno - 1].strip()) for h in handlers_of(module)
                if h.type is not None and is_blind(h) and not raises_it_again(h) and not is_marked(module, h.lineno)]
    suppressed = [(call.lineno, module.lines[call.lineno - 1].strip()) for call, name in calls_of(module)
                  if name == "contextlib.suppress" and any(dotted(arg).split(".")[-1] in BLIND_EXCEPTIONS for arg in call.args)
                  and not is_marked(module, call.lineno)]
    return sorted(handlers + suppressed)


def swallowed(module: Module) -> list[Found]:
    quiet = [h for h in handlers_of(module) if all(isinstance(s, ast.Pass) for s in h.body) and not is_marked(module, h.lineno)]
    return [(h.lineno, "an except that only passes") for h in quiet]


def empty_answers(fn: ast.AST, handler: ast.ExceptHandler) -> list[ast.stmt]:
    """What an `except` answers with nothing: a `return` of an empty value, or a name set to one that the function returns after the
    `try`."""
    returned = {n.value.id for n in own_nodes(fn) if isinstance(n, ast.Return) and isinstance(n.value, ast.Name)}
    direct: list[ast.stmt] = [n for n in ast.walk(handler) if isinstance(n, ast.Return) and is_empty_answer(n.value)]
    held: list[ast.stmt] = [n for n in ast.walk(handler) if isinstance(n, ast.Assign) and is_empty_answer(n.value)
                            and any(isinstance(target, ast.Name) and target.id in returned for target in n.targets)]
    return direct + held


def empty_answer_from_reader(module: Module) -> list[Found]:
    found: list[Found] = []
    for fn in (f for f in functions_of(module) if module.layer == "seam" or is_reader(f)):
        handlers = [n for n in own_nodes(fn) if isinstance(n, ast.ExceptHandler)]
        for handler, answer in ((h, a) for h in handlers for a in empty_answers(fn, h)):
            if not (is_marked(module, handler.lineno) or is_marked(module, answer.lineno)):
                found.append((answer.lineno, f"{fn.name} answers an empty value from an except"))
    return found


NO_BARE_EXCEPT = Rule("No bare `except:`: name what is caught.", bare_except)
NO_BLIND_EXCEPT = Rule("`except Exception` and `contextlib.suppress(Exception)` only with "
                       "`# noqa: BLE001 - <reason of three words or more>` "
                       "on the same line, unless the `except` raises again what it caught.", blind_except)
NO_SWALLOWED_FAILURE = Rule("No `except` that only passes: say what is done, or mark it `# noqa: BLE001 - <reason>`.", swallowed)
READER_SAYS_WHEN_IT_CANNOT_READ = Rule("A function of the seam, or a reader, never answers [], {}, () or None from inside an "
                                       "`except`: raise "
                                       "Unreadable, or mark the line `# noqa: BLE001 - <reason>`.", empty_answer_from_reader)


def allowed_by_a_person(reason: str) -> bool:
    """Whether a reason ends in `by <a person's name> on <a date that is one>`: an exception is somebody's, on a day."""
    found = ALLOWED_BY.search(reason)
    if found is None or any(word in NOT_A_PERSON for word in found.group("who").split()):
        return False
    try:
        datetime.date.fromisoformat(found.group("date"))
    except ValueError:
        return False
    return len(reason[: found.start()].split()) >= 3


def excused_paths(entries: tuple[str, ...] = EXCEPTIONS) -> set[str]:
    """The paths the exceptions excuse. Raises ValueError for an entry that is not "path: a reason, by Name on YYYY-MM-DD"."""
    paths = set()
    for entry in entries:
        path, _, reason = entry.partition(": ")
        if not path or not allowed_by_a_person(reason):
            raise ValueError(f'The exception "{entry}" must read "path: the reason in three words or more, by Name on YYYY-MM-DD": '
                             "a named person and a day.")
        paths.add(path)
    return paths


def offences(rule: Rule, modules: list[Module]) -> list[str]:
    """Every place the rule is broken, as `path:line  the sentence  (what was found)`, less the files with an exception."""
    excused = excused_paths()
    return [f"{m.path}:{line}  {rule.sentence}  ({what})" for m in modules if m.path not in excused for line, what in rule.find(m)]


BLIND = "try:\n    x()\nexcept Exception:%s\n    y()\n"
RAISED_AGAIN = "try:\n    x()\nexcept Exception as problem:\n    y()\n    %s\n"
READ_DAYS = "def read_days(root):\n    try:\n        return load(root)\n    except OSError:%s\n        %s\n"
FIND = "def find(root):\n    try:\n        return load(root)\n    except OSError:\n        %s\n"
FOUND = "def find(root):\n    try:\n        found = load(root)\n    except OSError:\n        %s\n    return found\n"
CAN_NOT = "raise Unreadable(root)"

DAMAGED_IS_FINE = "  # noqa: BLE001 - one damaged file must not stop the day"


PROOFS = (
    Proof(NO_BARE_EXCEPT, "try:\n    x()\nexcept OSError:\n    raise\n", "try:\n    x()\nexcept:\n    raise\n", 3),
    Proof(NO_BLIND_EXCEPT, BLIND % "  # noqa: BLE001 - one broken file must not stop the rest", BLIND % "", 3),
    Proof(NO_BLIND_EXCEPT, BLIND % "  # noqa: BLE001 - one broken file must not stop the rest", BLIND % "  # noqa: BLE001 - too short", 3),
    Proof(NO_BLIND_EXCEPT, "try:\n    x()\nexcept OSError:\n    y()\n",
          "try:\n    x()\nexcept (OSError, BaseException) as problem:\n    y()\n", 3),
    Proof(NO_SWALLOWED_FAILURE, "try:\n    x()\nexcept OSError:  # noqa: BLE001 - a missing file is no problem here\n    pass\n",
          "try:\n    x()\nexcept OSError:\n    pass\n", 3),
    Proof(READER_SAYS_WHEN_IT_CANNOT_READ, READ_DAYS % ("", "raise Unreadable('x')"), READ_DAYS % ("", "return []"), 5),
    Proof(READER_SAYS_WHEN_IT_CANNOT_READ, READ_DAYS % (DAMAGED_IS_FINE, "return {}"), READ_DAYS % ("", "return {}"), 5),
    Proof(READER_SAYS_WHEN_IT_CANNOT_READ, FIND % CAN_NOT, FIND % "return None", 5, SEAM),
    Proof(READER_SAYS_WHEN_IT_CANNOT_READ, FIND % CAN_NOT, FIND % "return ()", 5, SEAM),
    Proof(READER_SAYS_WHEN_IT_CANNOT_READ, FIND % CAN_NOT, FIND % "return list()", 5, SEAM),
    Proof(READER_SAYS_WHEN_IT_CANNOT_READ, FIND % CAN_NOT, FIND % "return", 5, SEAM),
    Proof(READER_SAYS_WHEN_IT_CANNOT_READ, FOUND % CAN_NOT, FOUND % "found = []", 5, SEAM),
    Proof(READER_SAYS_WHEN_IT_CANNOT_READ, FIND % "return None", FIND % "return None", 5, VIEW, SEAM),
    Proof(NO_BLIND_EXCEPT, "import contextlib\nwith contextlib.suppress(OSError):\n    x()\n",
          "import contextlib\nwith contextlib.suppress(Exception):\n    x()\n", 2),
    Proof(NO_BLIND_EXCEPT, "from contextlib import suppress\nwith suppress(Exception):  # noqa: BLE001 - the probe may be gone\n    x()\n",
          "from contextlib import suppress\nwith suppress(BaseException):\n    x()\n", 2),
    Proof(READER_SAYS_WHEN_IT_CANNOT_READ, "def build(root):\n    try:\n        return load(root)\n    except OSError:\n"
          "        return []\n",
          'def days(root):\n    """Reads the days of the repo."""\n    try:\n        return load(root)\n    except OSError:\n'
          "        return None\n", 6),
    Proof(NO_SWALLOWED_FAILURE, "try:\n    x()\nexcept OSError:  # noqa: BLE001 - a missing file is no problem here\n    pass\n",
          "try:\n    x()\nexcept OSError:\n    pass\n", 3, THE_POLLER),
    Proof(NO_BLIND_EXCEPT, BLIND % "  # noqa: BLE001 - one broken file must not stop the rest", BLIND % "", 3, SUPPORT),
    Proof(NO_BLIND_EXCEPT, RAISED_AGAIN % "raise", RAISED_AGAIN % "raise Other()", 3),
    Proof(NO_BLIND_EXCEPT, RAISED_AGAIN % "raise Other() from problem", RAISED_AGAIN % "raise problem.__class__()", 3),
    Proof(NO_BLIND_EXCEPT, RAISED_AGAIN % "if started:\n        raise problem",
          RAISED_AGAIN % "def later():\n        raise", 3, SUPPORT),
)
