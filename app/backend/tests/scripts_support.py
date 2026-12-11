"""The repo's scripts as modules, for the tests that hold them (tests/gates/). scripts/ is not a package and is on no path, so a script is
loaded from its own file, once, under its own name."""
from __future__ import annotations

import importlib.util
import sys
from types import ModuleType

import support

SCRIPTS = support.REPO_ROOT / "scripts"


def script(name: str) -> ModuleType:
    """scripts/<name>.py as a module. It is loaded once: every later ask answers the same module."""
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    if spec is None or spec.loader is None:
        raise ImportError(f"scripts/{name}.py cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module
