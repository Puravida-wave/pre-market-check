"""The order the workshop app is stopped in: its app first, so the agent and the terminal it started are ended before its socket is
closed, and the app is always stopped. The desk App's own order is held by app/backend/tests/test_launch.py."""
from __future__ import annotations

import unittest

from premarket.practice import Running


class Calls:
    """What was called, in order, on a fake server and a fake app."""

    def __init__(self, interrupt_in=None):
        self.order = []
        self._interrupt_in = interrupt_in

    def note(self, name):
        self.order.append(name)
        if name == self._interrupt_in:
            raise KeyboardInterrupt()


class FakeServer:
    def __init__(self, calls):
        self._calls = calls

    def shutdown(self):
        self._calls.note("shutdown")

    def server_close(self):
        self._calls.note("server_close")


class FakeApp:
    port = 1

    def __init__(self, calls):
        self._calls = calls

    def start(self):
        self._calls.note("start")

    def stop(self):
        self._calls.note("app.stop")


def stopped(kind, interrupt_in=None):
    calls = Calls(interrupt_in)
    running = kind(FakeServer(calls), FakeApp(calls))
    running._serving = True         # as if it had been started
    try:
        running.stop()
    except KeyboardInterrupt:
        pass
    return calls.order


class TheWorkshopsOrder(unittest.TestCase):
    def test_the_app_is_stopped_first(self):
        self.assertEqual(stopped(Running), ["app.stop", "shutdown", "server_close"])

    def test_the_server_is_closed_even_when_stopping_the_app_is_interrupted(self):
        self.assertEqual(stopped(Running, "app.stop"), ["app.stop", "shutdown", "server_close"])

    def test_the_app_was_stopped_before_a_second_ctrl_c_could_interrupt_the_closing(self):
        self.assertEqual(stopped(Running, "server_close")[0], "app.stop")


if __name__ == "__main__":
    unittest.main()
