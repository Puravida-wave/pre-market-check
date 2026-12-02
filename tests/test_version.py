"""One version everywhere: pyproject.toml and the package say the same."""
from __future__ import annotations

import re
import unittest

import support
from premarket import __version__


class OneVersion(unittest.TestCase):
    def test_pyproject_and_the_package_agree(self):
        pyproject = (support.REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        in_pyproject = re.search(r'^version = "([^"]+)"', pyproject, re.MULTILINE).group(1)
        self.assertEqual(in_pyproject, __version__)


if __name__ == "__main__":
    unittest.main()
