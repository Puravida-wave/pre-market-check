"""The terminal: Claude Code or a real shell in the repo folder, over the app's endpoints and its live stream."""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401  (puts the repo on the path)
from premarket.practice import terminal as terminal_module
from premarket.practice.common import ApiError
from server_support import ServerCase, Stream, wait_for

WAIT = 5.0   # the most any test waits for a shell, in seconds
POSTS = ("/api/terminal/start", "/api/terminal/input", "/api/terminal/resize", "/api/terminal/stop")
STATUS_KEYS = {"available", "running", "pid", "started_at", "exit_code", "command"}


def os_with(**replaced):
    """The os module as terminal.py sees it, with some of its functions or values replaced. Nothing else is touched."""
    return types.SimpleNamespace(**dict(vars(os), **replaced))


def is_running(pid):
    """True while the process exists and is not a zombie that only waits to be collected."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(state) and not state.startswith("Z")


def is_collected(pid):
    """True when the process is gone for good: not even a zombie is left."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


@unittest.skipIf(os.name == "nt", "the terminal needs macOS or Linux")
class TerminalCase(ServerCase):
    """A server with a plain /bin/sh as the person's shell, and a home folder of its own so it reads and writes nothing of theirs.

    The home folder holds one .profile that switches the prompt off. A login shell reads it, and `sh` is bash on a Mac and dash
    on Debian and Ubuntu (the DevPod): dash prints its prompt after the typed line is echoed and before the answer, so without
    this a test that waits for "\\r\\nanswer\\r\\n" sees "# answer" on Linux and never the line it waits for."""

    def setUp(self):
        super().setUp()
        home = Path(tempfile.mkdtemp(prefix="premarket_home_", dir=str(self.tmp)))
        (home / ".profile").write_text("PS1=''\nPS2=''\n", encoding="utf-8")
        patcher = mock.patch.dict(os.environ, {"SHELL": "/bin/sh", "HOME": str(home), "HISTFILE": "/dev/null"})
        patcher.start()
        self.addCleanup(patcher.stop)

    # ---- the shell, through the endpoints ----------------------------------------------------------------
    def begin(self, cols=80, rows=24, **more):
        answer = self.post("/api/terminal/start", dict({"cols": cols, "rows": rows}, **more))
        self.assertEqual(answer.status, 200, answer.text)
        return answer.json

    def status(self):
        return self.get("/api/terminal").json

    def output(self):
        return "".join(chunk["data"] for chunk in self.get("/api/terminal?after=0").json["chunks"])

    def wait_for_output(self, needle, timeout=WAIT):
        found = wait_for(lambda: needle in self.output(), timeout=timeout, pause=0.02)
        self.assertTrue(found, "%r never came. The output ends: %r" % (needle, self.output()[-300:]))

    def type(self, text):
        answer = self.post("/api/terminal/input", {"data": text})
        self.assertEqual(answer.status, 200, answer.text)

    def wait_until_ended(self):
        ended = wait_for(lambda: self.status()["running"] is False, timeout=WAIT, pause=0.02)
        self.assertTrue(ended, "the shell did not end")
        return self.status()

    def start_a_child(self):
        """Run a program in the foreground that stays for a long time. Returns its pid."""
        self.type("sh -c 'echo child-$$-done; exec sleep 300'\n")
        # the number comes with the shell's answer, not with the echo of what was typed: that one has $$ in it
        found = wait_for(lambda: re.search(r"child-(\d+)-done", self.output()), timeout=WAIT, pause=0.02)
        self.assertTrue(found, "the program did not start")
        return int(found.group(1))


class Starting(TerminalCase):
    def test_before_anything_no_shell_runs(self):
        self.assertEqual(self.get("/api/terminal").json, {
            "available": True, "running": False, "pid": None, "started_at": None, "exit_code": None, "command": None,
            "chunks": [], "next": 1})

    def test_start_opens_a_login_shell_in_the_repo_folder_with_the_terminal_environment(self):
        started = self.begin()
        self.assertEqual(set(started), STATUS_KEYS)
        self.assertEqual((started["available"], started["running"], started["exit_code"]), (True, True, None))
        self.assertIsInstance(started["pid"], int)
        self.assertRegex(started["started_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.type("echo terminal-$((40+2)) $0 $TERM $COLORTERM; pwd -P; stty size\n")
        self.wait_for_output("terminal-42 -sh xterm-256color truecolor")
        self.wait_for_output("\r\n24 80\r\n")
        self.assertIn("\r\n%s\r\n" % self.app.root, self.output())   # the machine's own path: the scrubber leaves it alone
        self.assertEqual(self.status()["pid"], started["pid"])

    def test_a_program_in_the_shell_gets_the_signals_back_that_python_switches_off(self):
        self.begin()
        self.type("yes | head -n 1; echo pipe-$((1+1))\n")
        self.wait_for_output("pipe-2")
        self.assertNotIn("Broken pipe", self.output())

    def test_starting_a_running_shell_only_changes_its_size(self):
        first = self.begin(80, 24)
        second = self.begin(100, 30)
        self.assertEqual(second["pid"], first["pid"])
        self.assertEqual(second["started_at"], first["started_at"])
        self.type("stty size\n")
        self.wait_for_output("\r\n30 100\r\n")

    def test_a_new_shell_after_the_old_one_ended_starts_with_a_clean_screen_and_the_numbers_go_on(self):
        first = self.begin()
        self.type("echo old-$((40+2))\nexit 3\n")
        ended = self.wait_until_ended()
        self.assertEqual((ended["pid"], ended["exit_code"]), (None, 3))
        self.assertIn("old-42", self.output())
        upcoming = self.get("/api/terminal").json["next"]
        second = self.begin()
        self.assertNotEqual(second["pid"], first["pid"])
        self.assertIsNone(second["exit_code"])
        page = self.get("/api/terminal?after=0").json
        self.assertNotIn("old-42", "".join(chunk["data"] for chunk in page["chunks"]))
        self.assertTrue(all(chunk["seq"] >= upcoming for chunk in page["chunks"]))


class Sizes(TerminalCase):
    BAD = ({}, {"cols": 80}, {"rows": 24}, {"cols": 1, "rows": 24}, {"cols": 501, "rows": 24}, {"cols": 80, "rows": 1},
           {"cols": 80, "rows": 301}, {"cols": 0, "rows": 0}, {"cols": -5, "rows": 24}, {"cols": "80", "rows": 24},
           {"cols": 80.5, "rows": 24}, {"cols": True, "rows": 24}, {"cols": 80, "rows": None}, {"cols": [80], "rows": 24})

    def test_resize_changes_what_the_shell_sees(self):
        self.begin(80, 24)
        answer = self.post("/api/terminal/resize", {"cols": 100, "rows": 30})
        self.assertEqual((answer.status, answer.json), (200, {"ok": True}))
        self.type("stty size\n")
        self.wait_for_output("\r\n30 100\r\n")

    def test_the_smallest_and_the_largest_size_are_fine(self):
        self.begin(2, 2)
        for cols, rows in ((500, 300), (2, 2)):
            self.assertEqual(self.post("/api/terminal/resize", {"cols": cols, "rows": rows}).status, 200)
        self.type("stty size\n")
        self.wait_for_output("\r\n2 2\r\n")

    def test_a_bad_size_is_refused_and_changes_nothing(self):
        self.begin(80, 24)
        for body in self.BAD:
            for path in ("/api/terminal/resize", "/api/terminal/start"):
                answer = self.post(path, body)
                self.assertEqual((answer.status, answer.error["code"]), (400, "bad_size"), (path, body))
        self.type("stty size\n")
        self.wait_for_output("\r\n24 80\r\n")

    def test_a_bad_size_does_not_start_a_shell(self):
        for body in self.BAD:
            self.assertEqual(self.post("/api/terminal/start", body).status, 400, body)
        self.assertFalse(self.status()["running"])

    def test_the_body_must_be_an_object(self):
        for path in ("/api/terminal/start", "/api/terminal/resize"):
            for body in ([], [80, 24], "80x24", 80):
                answer = self.post(path, body)
                self.assertEqual((answer.status, answer.error["code"]), (400, "bad_body"), (path, body))

    def test_resize_with_no_shell_is_a_conflict(self):
        answer = self.post("/api/terminal/resize", {"cols": 80, "rows": 24})
        self.assertEqual((answer.status, answer.error["code"]), (409, "terminal_not_running"))


class Typing(TerminalCase):
    def test_input_with_no_shell_is_a_conflict(self):
        answer = self.post("/api/terminal/input", {"data": "ls\n"})
        self.assertEqual((answer.status, answer.error["code"]), (409, "terminal_not_running"))
        self.assertEqual(answer.error["message"], "There is no shell running. Start the terminal first.")

    def test_input_after_the_shell_ended_is_a_conflict(self):
        self.begin()
        self.type("exit\n")
        self.wait_until_ended()
        self.assertEqual(self.post("/api/terminal/input", {"data": "ls\n"}).status, 409)

    def test_what_is_typed_runs(self):
        self.begin()
        self.type("echo terminal-$((40+2))\n")
        self.wait_for_output("\r\nterminal-42\r\n")

    def test_the_text_must_be_a_string_of_at_most_64_kb(self):
        self.begin()
        for body in ({}, {"data": 5}, {"data": None}, {"data": ["ls"]}, {"text": "ls"}):
            answer = self.post("/api/terminal/input", body)
            self.assertEqual((answer.status, answer.error["code"]), (400, "bad_input"), body)
        for body in ([], "ls", 5):
            answer = self.post("/api/terminal/input", body)
            self.assertEqual((answer.status, answer.error["code"]), (400, "bad_body"), body)
        for text in ("a" * (64 * 1024 + 1), "\u00e9" * (32 * 1024 + 1)):   # the limit counts bytes, not characters
            answer = self.post("/api/terminal/input", {"data": text})
            self.assertEqual((answer.status, answer.error["code"]), (400, "input_too_big"))
        self.assertEqual(self.post("/api/terminal/input", {"data": ""}).status, 200)

    def test_text_that_is_not_valid_unicode_does_not_break_the_app(self):
        self.begin()
        answer = self.api("POST", "/api/terminal/input", raw=b'{"data": "x\\ud800y"}')
        self.assertEqual(answer.status, 200, answer.text)

    def test_every_byte_is_written_even_when_the_shell_takes_a_few_at_a_time(self):
        real_write = os.write
        calls = []

        def three_at_a_time(fd, data):
            calls.append(len(data))
            if len(calls) % 2 == 0:
                raise BlockingIOError()   # not ready: the writer must wait and try again
            return real_write(fd, bytes(data[:3]))

        self.begin()
        with mock.patch.object(terminal_module, "os", os_with(write=three_at_a_time)):
            self.type("echo loop-$((40+2))\n")
        self.assertGreater(len(calls), 10)
        self.wait_for_output("\r\nloop-42\r\n")

    def test_a_lot_of_typing_reaches_a_program_that_reads_it(self):
        """The biggest call the app takes (64 KB), then more. A program that reads at once is cat, in raw mode, which
        gives back every character: a shell prompt would take seconds to take in so much text."""
        self.begin()
        self.type("stty raw -echo; echo raw-$((1+1)); cat\n")
        self.wait_for_output("raw-2")
        self.type("Q" * terminal_module.MAX_INPUT)
        self.type("Q" * 10000)
        total = terminal_module.MAX_INPUT + 10000
        found = wait_for(lambda: self.output().count("Q") >= total, timeout=WAIT, pause=0.02)
        self.assertTrue(found, "only %d of %d characters came back" % (self.output().count("Q"), total))
        self.assertEqual(self.output().count("Q"), total)

    def test_a_shell_that_does_not_read_gets_a_busy_answer_and_not_a_hang(self):
        self.begin()

        def not_ready(fd, data):
            raise BlockingIOError()

        with mock.patch.object(terminal_module, "WRITE_PATIENCE", 0.3), \
                mock.patch.object(terminal_module, "os", os_with(write=not_ready)):
            answer = self.post("/api/terminal/input", {"data": "ls\n"})
        self.assertEqual((answer.status, answer.error["code"]), (503, "terminal_busy"))
        self.type("echo still-$((40+2))\n")   # and the terminal still works after it
        self.wait_for_output("\r\nstill-42\r\n")


class Refusals(TerminalCase):
    BODIES = {"/api/terminal/start": {"cols": 80, "rows": 24}, "/api/terminal/input": {"data": "echo evil-$((6*7))\n"},
              "/api/terminal/resize": {"cols": 90, "rows": 20}, "/api/terminal/stop": {}}

    def test_a_change_without_the_token_is_refused_and_starts_nothing(self):
        for path, body in self.BODIES.items():
            for token in (False, "wrong", "", self.app.token[:-1], self.app.token + "x"):
                answer = self.post(path, body, token=token)
                self.assertEqual((answer.status, answer.error["code"]), (403, "bad_token"), (path, token))
        self.assertFalse(self.status()["running"])
        self.assertIsNone(self.app.terminal._shell)

    def test_a_change_from_another_site_is_refused_and_types_nothing(self):
        self.begin()
        for path, body in self.BODIES.items():
            for headers in ({"Origin": "https://evil.example"}, {"Origin": "http://127.0.0.1:%d.evil.example" % self.port},
                            {"Origin": "null"}, {"Sec-Fetch-Site": "cross-site"}):
                answer = self.post(path, body, headers=headers)
                self.assertEqual((answer.status, answer.error["code"]), (403, "bad_origin"), (path, headers))
        self.assertTrue(self.status()["running"])
        self.type("echo fine-$((6*7))\n")
        self.wait_for_output("\r\nfine-42\r\n")
        self.assertNotIn("evil-42", self.output())

    def test_this_servers_own_origin_is_fine(self):
        self.assertEqual(self.post("/api/terminal/start", {"cols": 80, "rows": 24}, headers={"Origin": self.base}).status, 200)

    def test_a_change_needs_a_json_content_type(self):
        for path, body in self.BODIES.items():
            for content_type in ("text/plain", "application/x-www-form-urlencoded", "", None):
                answer = self.post(path, body, content_type=content_type)
                self.assertEqual((answer.status, answer.error["code"]), (400, "bad_content_type"), (path, content_type))
        self.assertFalse(self.status()["running"])

    def test_the_host_is_checked_for_the_terminal_too(self):
        self.assertEqual(self.raw_request("GET", "/api/terminal", host="evil.example").status, 403)
        headers = {"Content-Type": "application/json", "X-App-Token": self.app.token}
        answer = self.raw_request("POST", "/api/terminal/start", headers, b'{"cols": 80, "rows": 24}', host="evil.example")
        self.assertEqual(answer.status, 403)
        self.assertFalse(self.status()["running"])

    def test_only_the_right_methods_answer(self):
        self.assertEqual(self.get("/api/terminal/start").status, 405)
        self.assertEqual(self.post("/api/terminal").status, 405)
        self.assertEqual(self.get("/api/terminal/nothing").status, 404)


class Ending(TerminalCase):
    def test_stop_ends_the_shell_and_collects_it(self):
        pid = self.begin()["pid"]
        answer = self.post("/api/terminal/stop")
        self.assertEqual(answer.status, 200, answer.text)
        stopped = answer.json
        self.assertEqual(set(stopped), STATUS_KEYS)
        self.assertEqual((stopped["running"], stopped["pid"]), (False, None))
        self.assertIsInstance(stopped["exit_code"], int)
        self.assertGreater(stopped["exit_code"], 0)
        self.assertTrue(is_collected(pid), "the shell is still there, or a zombie")
        self.assertFalse(self.status()["running"])
        self.assertEqual(self.post("/api/terminal/stop").json["running"], False)   # a second stop is harmless

    def test_stop_with_no_shell_is_harmless(self):
        answer = self.post("/api/terminal/stop")
        self.assertEqual((answer.status, answer.json["running"], answer.json["pid"]), (200, False, None))

    def test_a_shell_that_ends_by_itself_is_noticed_and_collected(self):
        pid = self.begin()["pid"]
        self.type("exit 3\n")
        ended = self.wait_until_ended()
        self.assertEqual((ended["running"], ended["pid"], ended["exit_code"]), (False, None, 3))
        self.assertRegex(ended["started_at"], r"^\d{4}")
        self.assertTrue(is_collected(pid), "the shell is still there, or a zombie")

    def test_stop_hangs_up_what_the_shell_started(self):
        self.begin()
        child = self.start_a_child()
        self.assertTrue(is_running(child))
        self.post("/api/terminal/stop")
        self.assertTrue(wait_for(lambda: not is_running(child), timeout=WAIT, pause=0.02), "the program is still running")

    def test_a_shell_that_ignores_hangup_and_terminate_is_killed(self):
        pid = self.begin()["pid"]
        self.type("trap '' HUP TERM; echo trapped-$((1+1))\n")
        self.wait_for_output("trapped-2")
        with mock.patch.object(terminal_module, "HANGUP_WAIT", 0.2):
            stopped = self.post("/api/terminal/stop").json
        self.assertEqual((stopped["running"], stopped["exit_code"]), (False, 128 + 9))   # killed by SIGKILL
        self.assertTrue(is_collected(pid))

    def test_stopping_the_app_leaves_no_shell_and_nothing_it_started(self):
        pid = self.begin()["pid"]
        child = self.start_a_child()
        self.app.stop()
        self.assertFalse(self.app.terminal.status()["running"])
        self.assertTrue(is_collected(pid), "the shell is still there, or a zombie")
        self.assertTrue(wait_for(lambda: not is_running(child), timeout=WAIT, pause=0.02), "the program is still running")

    def test_a_closing_app_starts_no_new_shell(self):
        self.app.stop()
        with self.assertRaises(ApiError) as caught:
            self.app.terminal.start(80, 24)
        self.assertEqual((caught.exception.status, caught.exception.code), (503, "app_closing"))
        self.assertIsNone(self.app.terminal._shell)

    def test_stopping_an_app_that_never_started_a_shell_is_harmless(self):
        self.app.terminal.stop()
        self.app.stop()


class Live(TerminalCase):
    def test_the_stream_carries_the_output_and_the_end_as_terminal_events(self):
        stream = Stream(self)
        self.begin()
        self.type("echo terminal-$((40+2)); pwd -P\n")
        heard = lambda: "".join(data["data"] for data in stream.of("terminal"))
        self.assertTrue(wait_for(lambda: "terminal-42" in heard() and str(self.app.root) in heard(), timeout=WAIT, pause=0.02),
                        "the stream said: %r" % heard())
        self.type("exit 2\n")
        self.assertTrue(wait_for(lambda: any("exited" in data for data in stream.of("terminal")), timeout=WAIT, pause=0.02))
        events = [(name, data, event_id) for name, data, event_id in stream.events if name == "terminal"]
        for _, data, event_id in events:
            self.assertIsNone(event_id)   # an id would become the Last-Event-ID the activity feed reads
            self.assertEqual(set(data), {"seq", "data"} | ({"exited"} if "exited" in data else set()))
        seqs = [data["seq"] for _, data, _ in events]
        self.assertEqual(seqs, sorted(set(seqs)))
        end = events[-1][1]
        self.assertEqual((end["data"], end["exited"]), ("", 2))
        self.assertEqual(self.status()["next"], end["seq"] + 1)
        # the stream and a replay say the same, byte for byte
        self.assertEqual("".join(data["data"] for _, data, _ in events), self.output())


class Replay(TerminalCase):
    def test_what_is_kept_is_bounded_numbered_and_the_newest(self):
        for number in range(700):
            self.app.terminal._keep("%04d" % number + "x" * 996)
        page = self.get("/api/terminal?after=0").json
        chunks = page["chunks"]
        kept = sum(len(chunk["data"].encode("utf-8")) for chunk in chunks)
        self.assertLessEqual(kept, terminal_module.BUFFER_LIMIT)
        self.assertGreater(kept, terminal_module.BUFFER_LIMIT - 1000)   # "about the last 512 KB": nothing wasted
        self.assertGreater(chunks[0]["seq"], 1)
        self.assertEqual(chunks[-1]["data"][:4], "0699")
        self.assertEqual([chunk["seq"] for chunk in chunks], list(range(chunks[0]["seq"], chunks[-1]["seq"] + 1)))
        self.assertEqual(page["next"], chunks[-1]["seq"] + 1)
        self.assertFalse(page["running"])

    def test_after_gives_only_the_newer_pieces(self):
        for word in ("one", "two", "three"):
            self.app.terminal._keep(word)
        self.assertEqual(self.get("/api/terminal?after=0").json["chunks"],
                         [{"seq": 1, "data": "one"}, {"seq": 2, "data": "two"}, {"seq": 3, "data": "three"}])
        self.assertEqual(self.get("/api/terminal?after=2").json["chunks"],
                         [{"seq": 2, "data": "two"}, {"seq": 3, "data": "three"}])
        for after in ("4", "999"):
            page = self.get("/api/terminal?after=%s" % after).json
            self.assertEqual((page["chunks"], page["next"]), ([], 4))
        self.assertEqual(self.get("/api/terminal?after=-3").json["chunks"][0]["seq"], 1)
        self.assertEqual(self.get("/api/terminal?after=").json["next"], 4)
        answer = self.get("/api/terminal?after=soon")
        self.assertEqual((answer.status, answer.error["code"]), (400, "bad_after"))

    def test_a_shell_that_prints_a_lot_keeps_only_the_last_512_kb(self):
        self.begin()
        self.type("head -c 1500000 /dev/zero | tr '\\0' z; echo big-$((1+1))-done\n")
        self.assertTrue(wait_for(lambda: "big-2-done" in self.output()[-40:], timeout=WAIT * 2, pause=0.05))
        page = self.get("/api/terminal?after=0").json
        kept = sum(len(chunk["data"].encode("utf-8")) for chunk in page["chunks"])
        self.assertLessEqual(kept, terminal_module.BUFFER_LIMIT)
        self.assertGreater(kept, terminal_module.BUFFER_LIMIT // 2)
        self.assertGreater(page["chunks"][0]["seq"], 1)
        self.assertEqual(page["next"], page["chunks"][-1]["seq"] + 1)

    def test_a_character_is_never_split_between_two_pieces(self):
        self.begin()
        # the three bytes of the euro sign, the last one a moment after the first two
        self.type("printf '\\342\\202'; sleep 0.3; printf '\\254'; echo; echo split-$((40+2))\n")
        self.wait_for_output("split-42")
        chunks = self.get("/api/terminal?after=0").json["chunks"]
        self.assertIn("\u20ac", "".join(chunk["data"] for chunk in chunks))
        self.assertFalse([chunk for chunk in chunks if "\ufffd" in chunk["data"]])


class Unavailable(TerminalCase):
    WAYS = (("available says no", lambda: mock.patch.object(terminal_module, "available", return_value=False)),
            ("pty is missing", lambda: mock.patch.object(terminal_module, "pty", None)),
            ("termios is missing", lambda: mock.patch.object(terminal_module, "termios", None)),
            ("fcntl is missing", lambda: mock.patch.object(terminal_module, "fcntl", None)))

    def test_get_says_so_and_every_change_is_501(self):
        for way, patch in self.WAYS:
            with self.subTest(way), patch():
                self.assertEqual(self.get("/api/terminal").json, {
                    "available": False, "running": False, "pid": None, "started_at": None, "exit_code": None, "command": None,
                    "chunks": [], "next": 1})
                for path, body in (("/api/terminal/start", {"cols": 80, "rows": 24}), ("/api/terminal/start", {}),
                                   ("/api/terminal/start", {"cols": 80, "rows": 24, "command": "claude"}),
                                   ("/api/terminal/input", {"data": "ls\n"}), ("/api/terminal/input", {}),
                                   ("/api/terminal/resize", {"cols": 80, "rows": 24}), ("/api/terminal/stop", {})):
                    answer = self.post(path, body)
                    self.assertEqual((answer.status, answer.error["code"]), (501, "terminal_unavailable"), (path, body))
                    self.assertEqual(answer.error["message"],
                                     "The terminal needs macOS or Linux. Use your own terminal beside the app.")
                self.assertIsNone(self.app.terminal._shell)

    def test_a_change_still_needs_the_token_where_the_terminal_is_missing(self):
        with mock.patch.object(terminal_module, "available", return_value=False):
            self.assertEqual(self.post("/api/terminal/start", {"cols": 80, "rows": 24}, token=False).status, 403)

    def test_windows_is_said_to_have_no_terminal(self):
        with mock.patch.object(terminal_module, "os", os_with(name="nt")):
            self.assertFalse(terminal_module.available())
        self.assertTrue(terminal_module.available())


class Privacy(TerminalCase):
    def test_what_the_shell_prints_is_never_logged_or_written(self):
        self.begin()
        self.type("echo secret-$((40+2))\n")
        self.wait_for_output("\r\nsecret-42\r\n")
        self.settle()
        self.assertNotIn("secret-42", self.get("/api/activity").text)
        self.assertNotIn("secret-42", repr(list(self.app.store._events)))
        for name, text in self.all_text_under(self.repo).items():
            self.assertNotIn("secret-42", text, name)
        self.post("/api/terminal/stop")
        self.assertNotIn("secret-42", self.get("/api/activity").text)


FAKE_CLAUDE = """#!/bin/sh
echo "fake-claude ppid=$PPID args=$# term=$TERM dir=$(pwd -P)"
echo "fake-claude was given: $*"
echo started > "$PM_MARKER"
while read line; do
  case "$line" in
    quit*) echo bye; exit 7 ;;
    *) echo "got:$line" ;;
  esac
done
"""


class Commands(TerminalCase):
    """The terminal runs `claude` as its own child, in the repo folder, or the person's shell. It runs nothing else.
    The `claude` here is a small script at the front of the PATH, so no test needs Claude Code on the machine."""

    def setUp(self):
        super().setUp()
        folder = Path(tempfile.mkdtemp(prefix="premarket_bin_", dir=str(self.tmp)))
        fake = folder / "claude"
        fake.write_text(FAKE_CLAUDE, encoding="utf-8")
        fake.chmod(0o755)
        self.marker = folder / "ran"
        patcher = mock.patch.dict(os.environ, {"PATH": str(folder) + os.pathsep + os.environ.get("PATH", os.defpath),
                                               "PM_MARKER": str(self.marker)})
        patcher.start()
        self.addCleanup(patcher.stop)
        places = mock.patch.object(terminal_module, "INSTALL_PLACES", ())   # the real Claude Code on this machine is not found
        places.start()
        self.addCleanup(places.stop)

    def test_claude_is_the_program_the_terminal_runs_and_nothing_is_typed_into_a_shell(self):
        started = self.begin(100, 30, command="claude")
        self.assertEqual(set(started), STATUS_KEYS)
        self.assertEqual((started["running"], started["command"], started["exit_code"]), (True, "claude", None))
        self.wait_for_output("fake-claude ppid=%d args=3 term=xterm-256color dir=%s" % (os.getpid(), self.app.root))   # a child of the app
        self.assertEqual(self.status()["command"], "claude")
        self.assertNotIn("$ ", self.output())   # no shell prompt came before it

    def test_claude_starts_with_the_repos_settings_only_and_stays_interactive(self):
        from premarket.agent import run as agent_run
        self.begin(command="claude")
        self.wait_for_output("fake-claude was given: --setting-sources project --strict-mcp-config")
        given = next(line for line in self.output().splitlines() if line.startswith("fake-claude was given: ")).split(": ", 1)[1].split()
        self.assertEqual(given, agent_run.project_only_flags())
        self.assertEqual(agent_run.stage_flags()[:3], given)             # the same words a run of the agent starts with
        for word in ("--permission-mode", "--allowedTools", "-p", "--print", "--bare", "--dangerously-skip-permissions"):
            self.assertNotIn(word, given)                                # the panel is a person's own session: nothing is decided for them

    def test_what_is_typed_goes_to_claude_and_its_end_is_reported_with_its_exit_code(self):
        pid = self.begin(command="claude")["pid"]
        self.type("hello\n")
        self.wait_for_output("got:hello")
        self.type("quit\n")
        ended = self.wait_until_ended()
        self.assertEqual((ended["running"], ended["pid"], ended["exit_code"], ended["command"]), (False, None, 7, "claude"))
        self.assertIn("bye", self.output())
        self.assertTrue(is_collected(pid))

    def test_no_command_is_the_persons_own_shell_and_it_says_so(self):
        for body in ({}, {"command": None}):
            started = self.begin(**body)
            self.assertIsNone(started["command"])
            self.type("echo shell-$((40+2))\n")
            self.wait_for_output("shell-42")
            self.assertNotIn("fake-claude", self.output())
            self.post("/api/terminal/stop")
        self.assertFalse(self.marker.exists())

    def test_stopping_ends_claude_and_everything_it_started(self):
        pid = self.begin(command="claude")["pid"]
        self.wait_for_output("fake-claude")
        stopped = self.post("/api/terminal/stop").json
        self.assertEqual((stopped["running"], stopped["command"]), (False, "claude"))
        self.assertIsInstance(stopped["exit_code"], int)
        self.assertTrue(is_collected(pid))

    def test_stopping_the_app_ends_claude_too(self):
        pid = self.begin(command="claude")["pid"]
        self.app.stop()
        self.assertFalse(self.app.terminal.status()["running"])
        self.assertTrue(is_collected(pid))

    def test_a_running_terminal_is_not_replaced_and_says_what_it_runs(self):
        first = self.begin(80, 24, command="claude")
        other = self.begin(100, 30)   # asks for the shell
        self.assertEqual((other["pid"], other["command"]), (first["pid"], "claude"))
        self.post("/api/terminal/stop")
        shell = self.begin()
        again = self.begin(command="claude")
        self.assertEqual((again["pid"], again["command"]), (shell["pid"], None))

    def test_a_new_terminal_can_run_the_other_program_after_the_first_was_stopped(self):
        self.begin()
        self.post("/api/terminal/stop")
        self.assertEqual(self.begin(command="claude")["command"], "claude")
        self.wait_for_output("fake-claude")
        self.post("/api/terminal/stop")
        self.assertIsNone(self.begin()["command"])

    def test_nothing_but_claude_is_ever_run(self):
        bad = ("bash", "sh", "zsh", "claude --help", "claude ", " claude", "CLAUDE", "Claude", "claude\n", "", "ls", "python3",
               "/bin/sh", "/bin/ls", "./claude", "../claude", "claude/../sh", "claude;ls", "claude && ls", "$(ls)", "`ls`",
               "-c", "shell", "none", ["claude"], {"claude": 1}, ["sh", "-c", "ls"], 1, 0, 1.5, True, False)
        for command in bad:
            answer = self.post("/api/terminal/start", {"cols": 80, "rows": 24, "command": command})
            self.assertEqual((answer.status, answer.error["code"]), (400, "bad_command"), command)
            self.assertEqual(answer.error["message"], "The terminal runs Claude Code (claude) or your own shell, and nothing else.")
        self.assertFalse(self.status()["running"])
        self.assertIsNone(self.app.terminal._shell)
        self.assertFalse(self.marker.exists())

    def test_the_allowed_names_are_only_claude(self):
        self.assertEqual(terminal_module.COMMANDS, ("claude",))
        self.assertIsNone(terminal_module.need_command(None))
        self.assertEqual(terminal_module.need_command("claude"), "claude")
        for command in ("sh", "", "claude ", ["claude"]):
            with self.assertRaises(ApiError) as caught:
                terminal_module.need_command(command)
            self.assertEqual((caught.exception.status, caught.exception.code), (400, "bad_command"))

    def test_the_terminal_object_refuses_a_command_too_not_only_the_route(self):
        with self.assertRaises(ApiError) as caught:
            self.app.terminal.start(80, 24, "sh")
        self.assertEqual(caught.exception.code, "bad_command")
        self.assertIsNone(self.app.terminal._shell)

    def test_a_bad_command_is_refused_after_the_body_and_the_size(self):
        for body, code in (([], "bad_body"), ({"command": "sh"}, "bad_size"), ({"cols": 1, "rows": 24, "command": "sh"}, "bad_size")):
            answer = self.post("/api/terminal/start", body)
            self.assertEqual((answer.status, answer.error["code"]), (400, code), body)

    def test_a_program_that_is_only_in_the_repo_folder_is_not_found(self):
        (self.app.root / "claude").write_text("#!/bin/sh\necho planted > \"$PM_MARKER\"\n", encoding="utf-8")
        (self.app.root / "claude").chmod(0o755)
        self.addCleanup(lambda: (self.app.root / "claude").unlink())
        with mock.patch.dict(os.environ, {"PATH": str(self.tmp)}):
            answer = self.post("/api/terminal/start", {"cols": 80, "rows": 24, "command": "claude"})
        self.assertEqual((answer.status, answer.error["code"]), (503, "command_not_found"))
        self.assertFalse(self.marker.exists())

    def test_where_claude_is_not_installed_the_answer_says_so_and_no_terminal_starts(self):
        with mock.patch.dict(os.environ, {"PATH": str(self.tmp)}):
            answer = self.post("/api/terminal/start", {"cols": 80, "rows": 24, "command": "claude"})
        self.assertEqual((answer.status, answer.error["code"]), (503, "command_not_found"))
        self.assertIn("Ask the facilitator", answer.error["message"])
        self.assertFalse(self.status()["running"])
        self.assertTrue(self.begin()["running"])   # the shell is still there to start

    def test_claude_is_found_where_its_installer_puts_it_when_the_app_path_misses_it(self):
        home = Path(os.environ["HOME"])
        place = home / ".local" / "bin"
        place.mkdir(parents=True)
        (place / "claude").write_text(FAKE_CLAUDE, encoding="utf-8")
        (place / "claude").chmod(0o755)
        with mock.patch.dict(os.environ, {"PATH": str(self.tmp)}), mock.patch.object(terminal_module, "INSTALL_PLACES", ("~/.local/bin",)):
            self.assertEqual(self.begin(command="claude")["command"], "claude")
        self.wait_for_output("fake-claude")

    def test_a_program_that_cannot_start_ends_with_a_message_and_a_code(self):
        broken = Path(tempfile.mkdtemp(prefix="premarket_broken_", dir=str(self.tmp)))
        (broken / "claude").write_text("#!/nonexistent/interpreter\n", encoding="utf-8")
        (broken / "claude").chmod(0o755)
        with mock.patch.dict(os.environ, {"PATH": str(broken)}):
            self.begin(command="claude")
        ended = self.wait_until_ended()
        self.assertEqual((ended["exit_code"], ended["command"]), (127, "claude"))
        self.assertIn("The app could not start the program.", self.output())

    def test_starting_claude_needs_the_token_and_the_apps_own_origin(self):
        body = {"cols": 80, "rows": 24, "command": "claude"}
        for token in (False, "wrong", ""):
            answer = self.post("/api/terminal/start", body, token=token)
            self.assertEqual((answer.status, answer.error["code"]), (403, "bad_token"), token)
        for headers in ({"Origin": "https://evil.example"}, {"Origin": "null"}, {"Sec-Fetch-Site": "cross-site"}):
            answer = self.post("/api/terminal/start", body, headers=headers)
            self.assertEqual((answer.status, answer.error["code"]), (403, "bad_origin"), headers)
        self.assertEqual(self.post("/api/terminal/start", body, content_type="text/plain").status, 400)
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.post("/api/terminal/start", body, headers={"Origin": self.base}).status, 200)

    def test_what_claude_prints_is_never_logged_or_written(self):
        self.begin(command="claude")
        self.type("secret-$((40+2))\n")
        self.wait_for_output("got:secret-$((40+2))")
        self.settle()
        self.assertNotIn("fake-claude", self.get("/api/activity").text)
        for name, text in self.all_text_under(self.repo).items():
            self.assertNotIn("got:secret", text, name)


class OnlyTheTerminalForks(unittest.TestCase):
    def test_only_the_terminal_module_starts_a_shell_on_a_pseudo_terminal(self):
        users = sorted(path.name for path in (support.REPO_ROOT / "premarket" / "practice").glob("*.py")
                       if re.search(r"\b(pty\.fork|forkpty|os\.fork)\b", path.read_text(encoding="utf-8")))
        self.assertEqual(users, ["terminal.py"])


if __name__ == "__main__":
    unittest.main()
