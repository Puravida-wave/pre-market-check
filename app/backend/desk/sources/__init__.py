"""The seam: the one place the App touches a file, to read it or to write it. It reads the files of a day, builds a path under the repo
folder and calls the engine; it writes the desk log (desk_log.py), the notes (notes.py) and the sandbox's copy (sandbox.py), and starts the
processes (processes.py).

Everything above it asks a question here and gets plain values back, or a sentence (UnreadableError) when a file cannot be used. What a
person changes is checked in desk/services and written here or by the engine's own code. If the data one day does not come as files, this
package is what is replaced."""
from __future__ import annotations

from desk.sources.agents import AgentFiles
from desk.sources.clocks import ClockFiles
from desk.sources.config import ConfigFiles
from desk.sources.days import DayFiles
from desk.sources.feedback import FeedbackFiles
from desk.sources.harness import HarnessFiles
from desk.sources.history import HistoryReader
from desk.sources.logs import LogFiles
from desk.sources.marks import MarkFiles
from desk.sources.memory import MemoryFiles
from desk.sources.notes import NoteFile
from desk.sources.run import RunFiles
from desk.sources.shape import DataApp
from desk.sources.spend import SpendFiles
from desk.sources.stamp import Stamp
from desk.sources.work import WorkFiles


class Source:
    """What the dashboard asks of the data, one part for each kind of file: `days`, `run`, `config`, `harness`, `agents`, `spend`, `logs`,
    `feedback`, `notes`, `memory`, `marks`, `work`, `clocks`, `history` and `stamp`. `mode` says which data it is."""

    def __init__(self, app: DataApp, opening_day: str) -> None:
        self._app = app
        self.mode = app.mode
        self.opening_day = opening_day
        self.run = RunFiles(app)
        self.days = DayFiles(app, self.run)
        self.config = ConfigFiles(app)
        self.logs = LogFiles(app)
        self.harness = HarnessFiles(app)
        self.agents = AgentFiles(app)
        self.spend = SpendFiles(app, self.logs)
        self.notes = NoteFile(app)
        self.memory = MemoryFiles(app)
        self.marks = MarkFiles(app)
        self.feedback = FeedbackFiles(app, self.notes)
        self.work = WorkFiles(app)
        self.clocks = ClockFiles(app)
        self.history = HistoryReader(app)
        self.stamp = Stamp(app)

    def sandbox_made_at(self) -> str | None:
        """When the sandbox's copy was made, or None when the dashboard shows the real record."""
        sandbox = self._app.sandbox
        return sandbox.made_at if sandbox is not None else None
