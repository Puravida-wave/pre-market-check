"""What a process the App started prints, kept in memory while it runs: its whole lines, each line with text numbered from 1 in the order
it printed them, with when its end was heard, read on a thread of its own so the process never waits on a full pipe (or, for a command
the App runs in its own request, each line as the App hears it). A blank line (empty, or only spaces) stays in the text and has no
number: a reader of the lines is never given one, nor told it missed one. A line waits for its end, and the part of a line the process
printed last shows as a line once it lets go of its output. The last 64 KB are kept, at most KEEP_LINES lines, and the lines let go are
counted, so a reader that asks for the lines after the last one it was given (the live log) is told how many it missed. It can be read
at any time while the process runs. Nothing of it is written to disk."""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from io import BufferedIOBase

from premarket.core.timeutil import now_z

KEEP = 64 * 1024          # bytes of what a process prints that are kept: the last ones, as whole lines (a longer line keeps its end)
KEEP_LINES = 4096         # the most lines kept, however short
READ = 8 * 1024           # the most bytes taken from the pipe in one read
CONTINUATION = 0xC0       # the top two bits of a byte that continues a character in UTF-8 are 10
CONTINUES = 0x80
END = b"\n"


def from_a_whole_character(kept: bytes) -> bytes:
    """The bytes from the first one that begins a character: a cut can fall inside one, and half a character is not text."""
    start = 0
    while start < min(len(kept), 3) and kept[start] & CONTINUATION == CONTINUES:
        start += 1
    return kept[start:]


@dataclass(frozen=True)
class Printed:
    """One line with text a process printed: its number (from 1, among its lines with text), when its end was heard (`at`, ISO 8601
    UTC; `heard`, the monotonic clock in nanoseconds, which puts the lines and the moments of every process in the order the App heard
    them), and its text, with no line end."""

    n: int
    at: str
    heard: int
    text: str


@dataclass(frozen=True)
class Since:
    """What a process printed after one of its lines: how many lines with text it printed in all, how many of them after that line were
    let go, the ones after it that are kept, and whether its output is still being read."""

    printed: int
    let_go: int
    lines: tuple[Printed, ...]
    reading: bool


class Output:
    """The end of what one process prints, both its streams together, as a terminal shows them."""

    def __init__(self, keep: int = KEEP, keep_lines: int = KEEP_LINES) -> None:
        self._keep = keep
        self._keep_lines = keep_lines
        self._lines: deque[tuple[str, Printed | None, int]] = deque()   # each kept line: its text, its number (None: blank), its bytes
        self._held = 0                  # the bytes of the kept lines
        self._part = bytearray()        # what was printed after the last line end
        self._part_cut = False          # the part lost its beginning to the bound
        self._count = 0                 # the lines with text numbered so far
        self._open_end = False          # the last line had no line end: it showed when the output was let go
        self._cut = False
        self._reading = False
        self._lock = threading.Lock()
        self._ended = threading.Event()

    def fill(self, stream: BufferedIOBase) -> None:
        """Read the stream until the process lets go of it, keeping its last lines. It runs on a thread of its own, and takes what the
        pipe holds as soon as it holds anything (read1), so each line is heard as it is printed, not once READ bytes have come. A pipe
        that breaks under it ends the reading, and what was kept is said to be cut, because there may have been more. The part of a line
        left when the reading ends is a line of its own."""
        with self._lock:
            self._reading = True
        try:
            for chunk in iter(lambda: stream.read1(READ), b""):
                self._take(chunk, cut=False)
        except OSError:
            self._take(b"", cut=True)
        finally:
            stream.close()
            with self._lock:
                if self._part:
                    self._line(bytes(self._part), ended=False)
                    self._part.clear()
                self._reading = False
            self._ended.set()

    def _take(self, chunk: bytes, cut: bool) -> int | None:
        """Keep a chunk: each line it ends is kept, the rest waits for its end. Answers the number of the last line it numbered, None
        when it numbered none."""
        number = None
        with self._lock:
            self._cut = self._cut or cut
            self._part += chunk
            while END in self._part:
                at = self._part.index(END)
                said = self._line(bytes(self._part[:at]), ended=True)
                number = said if said is not None else number
                del self._part[:at + 1]
            if len(self._part) > self._keep:
                del self._part[:len(self._part) - self._keep]
                self._part_cut = self._cut = True
            self._bound()
            return number

    def _line(self, raw: bytes, ended: bool) -> int | None:
        """Keep one line, numbered when it has text, and answer its number: a blank line (empty, or only spaces) has none. A line longer
        than all that is kept keeps its end. The caller holds the lock."""
        room = self._keep - (1 if ended else 0)
        cut, self._part_cut = self._part_cut or len(raw) > room, False
        if len(raw) > room:
            raw = raw[len(raw) - room:]
        self._cut = self._cut or cut
        text = (from_a_whole_character(raw) if cut else raw).decode("utf-8", errors="replace")
        printed = None
        if text.strip():
            self._count += 1
            printed = Printed(self._count, now_z(), time.monotonic_ns(), text)
        self._lines.append((text, printed, len(raw) + (1 if ended else 0)))
        self._held += self._lines[-1][2]
        self._open_end = not ended
        return printed.n if printed is not None else None

    def _bound(self) -> None:
        """Let go of the oldest lines until what is kept is within the bounds. The caller holds the lock."""
        while self._lines and (self._held + len(self._part) > self._keep or len(self._lines) > self._keep_lines):
            self._held -= self._lines.popleft()[2]
            self._cut = True

    def add(self, text: str) -> int | None:
        """Keep a line the App heard a command of its own process print (the engine's lines, as child.cli gives them), and answer its
        number: None for a blank line, which has none."""
        return self._take((text + "\n").encode("utf-8"), cut=False)

    def wait(self, seconds: float) -> bool:
        """Wait until the process let go of its output, `seconds` at most. True when it did."""
        return self._ended.wait(seconds)

    def taken(self, seconds: float) -> tuple[str, bool]:
        """(the text kept, True when the process printed more than that), once the process let go of its output, or after `seconds` when
        something it started still holds it. A byte that is not UTF-8 is shown as the replacement character."""
        self.wait(seconds)
        return self.so_far()

    def so_far(self) -> tuple[str, bool]:
        """(the text kept until now, True when more than that was printed), at once, while the process still prints."""
        with self._lock:
            lines = [text for text, _, _ in self._lines]
            ends = "" if self._open_end or not lines else "\n"
            part = from_a_whole_character(bytes(self._part)) if self._part_cut else bytes(self._part)
            return "\n".join(lines) + ends + part.decode("utf-8", errors="replace"), self._cut

    def since(self, after: int) -> Since:
        """What was printed after line `after`: the kept lines with text after it and how many of those after it were let go."""
        with self._lock:
            numbered = [printed for _, printed, _ in self._lines if printed is not None]
            first = numbered[0].n if numbered else self._count + 1
            kept = tuple(line for line in numbered if line.n > after)
            return Since(self._count, max(0, first - 1 - after), kept, self._reading)
