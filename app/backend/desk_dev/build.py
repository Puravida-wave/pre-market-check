"""`python3 -m desk_dev.build`: build the App's page, `cd app/frontend && npm run build` (it type-checks, then writes app/frontend/dist,
which the App serves). `./pm start` runs it first when the page is missing or older than its sources (premarket/cli/shortcuts.py decides
that).

Exit codes: 0 built; 1 the build failed (npm's own lines are above); 2 this machine cannot build the page (Node.js, npm or the page's
packages are missing: the sentence says what to run), and then nothing was built. `./pm start` reads that 2 to start with the page as it was
last built, when there is one."""
from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable, Sequence

from desk_dev.machine import Machine
from desk_dev.preflight import toolchain_problems

NOT_POSSIBLE = 2
Run = Callable[..., "subprocess.CompletedProcess[bytes]"]


def main(argv: Sequence[str] | None = None, machine: Machine | None = None, run: Run = subprocess.run) -> int:
    """Check what the build needs, say the command, and run it as a list of words in app/frontend. Ctrl+C is 130."""
    if list(argv if argv is not None else sys.argv[1:]):
        print("python3 -m desk_dev.build takes no words.", file=sys.stderr)
        return 2
    machine = machine or Machine()
    found = toolchain_problems(machine)
    if found:
        for sentence in found:
            print(sentence, file=sys.stderr)
        return NOT_POSSIBLE
    print("Running: cd app/frontend && npm run build", flush=True)
    try:
        done = run([machine.which("npm") or "npm", "run", "build"], cwd=str(machine.layout.frontend), check=False)
    except KeyboardInterrupt:
        print("Stopped.", file=sys.stderr)
        return 130
    except OSError as problem:
        print(f"npm could not be started: {problem.strerror or problem}.", file=sys.stderr)
        return NOT_POSSIBLE
    return 0 if done.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
