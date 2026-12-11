"""`python3 -m desk` as tests/test_launch_ports.py starts it: with a default port and a count of ports after it of the test's own, never
8800, and a record of every port the App tries, written by the App's own process as it tries each one. The record is one JSON line a try,
in the order of the tries: {"port": the port, "errno": the error number the system answered when the App could not open it, or null when
it opened it}. It is the App's own view of why it moved, taken at the moment it tried: a port looked at afterwards may have been taken or
let go by another program in between.

    python3 ports_driver.py <root> <default port> <count> <record> [the command's own words]"""
from __future__ import annotations

import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from desk import main

Opening = Callable[..., main.Serving]


def noted(record: Path, port: int, errno: int | None) -> None:
    """Add one try to the record, on disk before the App goes on."""
    with record.open("a", encoding="utf-8") as file:
        file.write(json.dumps({"port": port, "errno": errno}) + "\n")


def recording(record: Path, opening: Opening) -> Opening:
    """`opening` (desk/main.py `serving_on`, the one way the App opens a port) with each try written to the record as it ends."""
    def tried(port: int, **given: object) -> main.Serving:
        try:
            running = opening(port, **given)
        except OSError as problem:
            noted(record, port, problem.errno)
            raise
        noted(record, port, None)
        return running
    return tried


def run(words: Sequence[str]) -> int:
    """Serve as `python3 -m desk --no-open` with the default port and the count given, recording every try: the command's exit code."""
    root, default, count, record, *more = words
    main.serving_on = recording(Path(record), main.serving_on)
    program = main.program_of("sandbox", default_port=int(default), fallback_count=int(count))
    return main.serve(["--root", root, "--no-open", *more], program)


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
