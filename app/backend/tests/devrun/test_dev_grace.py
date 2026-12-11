"""The launcher's grace against the App's own stop: `./pm dev` restarts the backend on every save, and the backend stops the runs
it started before it ends. If the launcher killed the backend sooner, a run (the agents, a recheck, the scheduler) would go on with
nothing watching it."""

from __future__ import annotations

from desk.sources.processes import GRACE
from desk_dev.supervise import Timing


def test_the_launcher_waits_longer_than_the_app_takes_to_stop_a_run_it_started() -> None:
    # The App sends Ctrl+C, waits GRACE, sends it again, waits GRACE, then kills: two graces, and a moment for the kill to land.
    assert Timing().grace > 2 * GRACE
