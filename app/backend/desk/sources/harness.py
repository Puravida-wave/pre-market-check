"""The walls around the agents as they stand now: each read from the settings and files that hold it, by the checks the workshop's
ready check and the runners already use. The one check that starts a process (the guard hook asked about a test call) is made once for a
launch, and again when the sandbox's copy is made again; every other line is read each time."""
from __future__ import annotations

import threading
from dataclasses import dataclass

from premarket.agent import stage as agent_stage
from premarket.core.timeutil import now_z
from premarket.launch import headless, ready
from premarket.launch import lab as lab_module

from desk.sources.shape import DataApp
from desk.sources.unreadable import unreadable_on_disk_error


@dataclass(frozen=True)
class Check:
    """One wall: whether it holds now, and the sentence that says so (or what to put back)."""

    ok: bool
    sentence: str


def verdict(problem: str | None, holds: str) -> Check:
    """A wall holds when no sentence says otherwise: the check's own sentence is what is shown when it does not."""
    return Check(problem is None, holds if problem is None else problem)


def switch_check(root: str) -> Check:
    """The switch can be read. A switch a person turned off is working: it is the file that cannot be read that is not."""
    _, sentence, _ = ready.check_stage(root)
    return Check(agent_stage.switched_off(root) in (None, agent_stage.SWITCHED_OFF), sentence)


def models_check(root: str) -> Check:
    """The model is pinned to a full name, and the limits of a run can be read, as the ready check says it."""
    status, sentence, _ = ready.check_model(root)
    return Check(status == ready.OK, sentence)


@unreadable_on_disk_error
class HarnessFiles:
    """Each wall of the harness as `Check`s, by the name of the wall."""

    def __init__(self, app: DataApp) -> None:
        self._app = app
        self._lock = threading.Lock()
        self._asked: tuple[int, Check] | None = None

    def checks(self) -> dict[str, Check]:
        """Every wall as it stands now, in the order the page shows them."""
        root, lab = self._app.root, lab_module.Lab(self._app.root)
        return {
            "hook_wired": verdict(headless.wiring_problem(lab), "The settings run the guard hook before every Bash, Write and Edit call."),
            "hook_refuses": self._refusal(),
            "stop_check": verdict(headless.stop_problem(lab), "The settings run the stop check when the agent is about to finish."),
            "deny_rules": verdict(headless.deny_problem(lab), "Every deny rule for the locked actions, the helpers and the workflows is in "
                                  "the settings."),
            "switch": switch_check(str(root)),
            "models": models_check(str(root)),
            "connectors": verdict(headless.connector_problem(lab), "A run starts with --strict-mcp-config and the settings deny every "
                                  f"connector ({headless.CONNECTOR_RULE}).")}

    def _refusal(self) -> Check:
        """The guard hook asked a test call, once for this launch and again for each new copy of the sandbox."""
        sandbox = self._app.sandbox
        generation = sandbox.generation if sandbox is not None else 0
        with self._lock:
            if self._asked is None or self._asked[0] != generation:
                self._asked = (generation, self._ask())
            return self._asked[1]

    def _ask(self) -> Check:
        """Ask the hook the two test calls the runners ask, and say when."""
        status, sentence, _ = ready.check_guard(headless.asked_of_hook(str(self._app.root), headless.refusal_problem))
        return Check(status == ready.OK, f"{sentence} The test call was checked once for this launch, at {now_z()}.")
