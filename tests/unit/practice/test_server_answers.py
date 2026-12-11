"""What the workshop app answers where the desk dashboard's work changed shared code: each is a way it answers, pinned.

The first class is what did not change (a read of a damaged file is as it was). The second is what changed and the owner accepted: every
change of a person's record refuses a damaged file, a name or a note with a character nobody can see, a word nobody can read back."""
from __future__ import annotations

import contextlib
import errno
import inspect
import io
import signal
import unittest
from types import SimpleNamespace

from premarket import practice as server
from server_support import ServerCase

LIMIT = "borrow.min_approval_ratio"


class ReadsAreAsTheyWere(ServerCase):
    def test_the_desk_with_a_damaged_people_file_still_shows_nobody(self):
        people = self.repo / "config" / "people.json"
        people.write_text(people.read_text(encoding="utf-8")[:20], encoding="utf-8")
        answer = self.get("/api/desk")
        self.assertEqual(answer.status, 200)
        self.assertEqual(answer.json["people"], [])
        self.assertEqual(sorted(answer.json), ["people", "roles"])


class ChangesRefuseWhatCannotBeRead(ServerCase):
    def test_a_damaged_people_file_refuses_a_saved_person_and_stays_as_it_is(self):
        people = self.repo / "config" / "people.json"
        text = people.read_text(encoding="utf-8")[:20]
        people.write_text(text, encoding="utf-8")
        answer = self.put("/api/desk", {"name": "Zed Tester", "role": "engineer", "codes": True, "by": "Zed Tester"})
        self.assertEqual((answer.status, answer.error["code"]), (409, "desk_unreadable"))
        self.assertEqual(people.read_text(encoding="utf-8"), text)

    def test_a_name_that_the_note_of_a_limit_cannot_give_back_is_refused_and_the_file_stays(self):
        limits = self.repo / "config" / "thresholds.json"
        before = limits.read_bytes()
        answer = self.put("/api/settings", {"key": LIMIT, "value": 0.85, "by": "Mal at 1999-01-01T00:00:00Z. Why: x"})
        self.assertEqual((answer.status, answer.error["code"]), (400, "bad_name_text"))
        self.assertNotIn("Mal", answer.text)
        self.assertEqual(limits.read_bytes(), before)


class TheWorkshopAppStopsAndNamesItselfAsBefore(unittest.TestCase):
    """The program of the dashboard passes its own host and its own signals. The workshop app passes nothing, and does what it always did."""

    def handlers(self, names):
        return {name: signal.getsignal(getattr(signal, name)) for name in names}

    def test_it_stops_on_ctrl_c_and_on_a_plain_kill_and_not_on_a_closed_terminal(self):
        names = ("SIGINT", "SIGTERM", "SIGHUP")
        saved = self.handlers(names)
        try:
            for name in names:
                signal.signal(getattr(signal, name), signal.SIG_DFL)
            server.stop_when_told()
            now = self.handlers(names)
        finally:
            for name, handler in saved.items():
                signal.signal(getattr(signal, name), handler)
        self.assertEqual({name: handler is server.stop_on_signal for name, handler in now.items()},
                         {"SIGINT": True, "SIGTERM": True, "SIGHUP": False})

    def test_it_is_served_on_the_signals_and_the_host_it_has_always_had_unless_a_program_says_otherwise(self):
        asked = inspect.signature(server.serve_until_stopped).parameters
        self.assertEqual((asked["host"].default, asked["signals"].default), ("localhost", ("SIGINT", "SIGTERM")))
        self.assertEqual(server.address_of(8765), "http://localhost:8765")
        self.assertEqual(server.address_of(8800, "127.0.0.1"), "http://127.0.0.1:8800")


class AnAppSaysItIsOnAnotherPortOnlyWhenItsPortWasBusy(unittest.TestCase):
    """`open_on_free_port` with a stand-in for the server: it is opened on the port it is offered, unless that one is in `busy`."""

    def opened(self, default, busy=(), port=None):
        def create(number):
            if number in busy:
                raise OSError(errno.EADDRINUSE, "Address already in use")
            return SimpleNamespace(app=SimpleNamespace(port=number or 54321))

        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            running, code = server.open_on_free_port(create, server.Program("dashboard", "The dashboard", default, 20, "127.0.0.1"), port)
        return running.app.port, code, said.getvalue()

    def test_a_default_port_that_was_busy_is_said_with_the_address_the_program_is_on(self):
        self.assertEqual(self.opened(8800, busy=(8800,)), (8801, 0, "Port 8800 is busy, so the dashboard is on http://127.0.0.1:8801\n"))

    def test_a_default_port_that_was_free_is_not_said_at_all(self):
        self.assertEqual(self.opened(8800), (8800, 0, ""))

    def test_a_port_of_zero_is_a_port_the_system_chooses_so_it_is_never_busy_and_nothing_is_said(self):
        self.assertEqual(self.opened(0), (54321, 0, ""))
        self.assertEqual(self.opened(8800, port=0), (54321, 0, ""))


class ARoutingTableThatIsNotATableOfRoutesIsASentenceNotACrash(ServerCase):
    def test_a_setting_of_a_route_is_refused_with_the_name_of_the_file_and_the_file_stays_as_it_is(self):
        routing = self.repo / "config" / "routing.json"
        for text in ('{"routes": 5}', '{"routes": "none"}', '{"routes": [1]}'):
            routing.write_text(text, encoding="utf-8")
            answer = self.put("/api/settings", {"key": "recheck.borrow_broker_side", "value": 20, "by": "Ana Silva"})
            self.assertEqual((answer.status, answer.error["code"]), (400, "bad_setting"), text)
            self.assertIn("routing.json", answer.error["message"])
            self.assertEqual(routing.read_text(encoding="utf-8"), text)
