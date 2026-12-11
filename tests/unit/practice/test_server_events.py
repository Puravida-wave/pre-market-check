"""The activity feed, the watcher and the live stream: what the person sees while a run goes on."""
from __future__ import annotations

import json
import shutil
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

import support  # noqa: F401  (puts the repo on the path)
from premarket.practice import handler as handler_module
from premarket.practice.activity import describe_call, scenario_in
from premarket.practice.watch import EMPTY, run_version
from server_support import ServerCase, Stream, wait_for

EVENT_KEYS = ["actor", "blocked", "detail", "kind", "scenario", "seq", "source", "text", "ts"]


class Sentences(unittest.TestCase):
    def test_each_kind_of_call_is_said_in_one_plain_sentence(self):
        cases = [
            (("Bash", "python3 -m premarket run lab_day"), ("command", "ran python3 -m premarket run lab_day")),
            (("PowerShell", "python3 -m premarket steps"), ("command", "ran python3 -m premarket steps")),
            (("Read", "runs/lab_day/evidence.json", "runs/lab_day/evidence.json"), ("read", "read runs/lab_day/evidence.json")),
            (("Grep", "UBS in inputs", "inputs", "UBS"), ("search", 'searched for "UBS" in inputs')),
            (("Grep", "x", None, "x"), ("search", 'searched for "x"')),
            (("Glob", "**/*.md", None, "**/*.md"), ("search", "looked for files named **/*.md")),
            (("Write", "runs/lab_day/findings.json", "runs/lab_day/findings.json"), ("write", "wrote runs/lab_day/findings.json")),
            (("Edit", "premarket/checks/check_03_borrow.py", "premarket/checks/check_03_borrow.py"),
             ("write", "edited premarket/checks/check_03_borrow.py")),
            (("Agent", "handed work to prices-positions", None, None, "prices-positions", "look into borrow"),
             ("delegate", "handed work to prices-positions")),
            (("Task", "x", None, None, None, None), ("delegate", "handed work to a specialist")),
            (("Skill", "skill premarket-run lab_day"), ("command", "started the skill premarket-run lab_day")),
            (("TodoWrite", "TodoWrite"), ("say", "updated its to-do list")),
            (("WebFetch", "WebFetch"), ("command", "used the WebFetch tool")),
            (("mcp__mail__send", "x"), ("command", "used the connector mail send")),
            (("", ""), ("command", "a call the hook could not read")),
        ]
        for args, (kind, text) in cases:
            got = describe_call(*args)
            self.assertEqual((got[0], got[1]), (kind, text), args)
            for bad in ("\u2014", ";"):
                self.assertNotIn(bad, got[1])

    def test_a_blocked_call_is_a_blocked_event_that_says_what_was_refused(self):
        for args, text in ((("Bash", "curl example.com"), "was blocked from running curl example.com"),
                           (("Read", "evals/golden/x.json", "evals/golden/x.json"), "was blocked from reading evals/golden/x.json"),
                           (("Write", "agent.json", "agent.json"), "was blocked from writing agent.json"),
                           (("Edit", "agent.json", "agent.json"), "was blocked from editing agent.json"),
                           (("Agent", "x", None, None, "prices-positions"), "was blocked from handing work to prices-positions"),
                           (("mcp__x", "x"), "was blocked from using a connector")):
            got = describe_call(*args, blocked=True)
            self.assertEqual((got[0], got[1]), ("blocked", text))

    def test_the_day_a_call_is_about_is_found_in_the_command_or_the_path(self):
        known = {"lab_day", "worst_case", "practice"}
        for text, day in (("python3 -m premarket run lab_day --until 3", "lab_day"), ("runs/worst_case/evidence.json", "worst_case"),
                          ("inputs/practice/borrow_check.csv", "practice"), ("python3 -m premarket recheck lab_day", "lab_day"),
                          ("skill premarket-run recheck worst_case", "worst_case"), ("python3 -m premarket cite nope", None),
                          ("runs/last.json", None), ("python3 -m premarket steps", None), ("", None)):
            self.assertEqual(scenario_in(text, known), day, text)


class Feed(ServerCase):
    def events(self, after=0):
        return self.get("/api/activity?after=%d" % after).json

    def test_the_feed_starts_empty_and_each_event_has_the_contract_shape(self):
        self.assertEqual(self.events(), {"events": [], "next": 1})
        self.run_day()
        page = self.events()
        self.assertEqual(len(page["events"]), 1)
        event = page["events"][0]
        self.assertEqual(sorted(event), EVENT_KEYS)
        self.assertEqual((event["seq"], event["source"], event["actor"], event["kind"], event["blocked"], event["scenario"]),
                         (1, "engine", "engine", "command", False, "lab_day"))
        self.assertEqual(event["text"], "ran steps 1 to 6 for lab_day")
        self.assertRegex(event["ts"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(page["next"], 2)

    def test_the_commands_and_the_decisions_are_each_one_event_and_nothing_else_is(self):
        self.run_day(phase="post-open", until=3)
        self.run_day()
        self.write_findings()
        self.post("/api/runs/lab_day/cite")
        self.post("/api/runs/lab_day/recheck")
        self.post("/api/runs/lab_day/score")
        self.write_draft()
        self.post("/api/runs/lab_day/approvals", {"draft": "Broker.md", "by": "Ana Ruiz", "decision": "rejected"})
        events = self.events()["events"]
        self.assertEqual([(e["source"], e["actor"], e["kind"], e["text"]) for e in events], [
            ("engine", "engine", "command", "ran steps 1 to 3 for lab_day in the post-open phase"),
            ("engine", "engine", "command", "ran steps 1 to 6 for lab_day"),
            ("engine", "engine", "command", "checked the citations for lab_day: all hold"),
            ("engine", "engine", "command", "rechecked lab_day against the run before"),
            ("engine", "engine", "command", "scored lab_day against the answer keys"),
            ("person", "Ana Ruiz", "decision", "rejected Broker.md. Nothing was sent.")])
        self.assertEqual({e["scenario"] for e in events}, {"lab_day"})
        before = self.events()["next"]
        # the changes a person makes to the data and the answer key are each one event, under their name
        self.put("/api/scenarios/practice/cell", {"by": "Ana Silva", "path": "borrow_check.csv", "line": 3, "column": "BorrowUtilisationStats.ApprovedBorrowDollars", "value": ""})
        self.put("/api/answer-key/lab_day", {"by": "Ana Silva", "expected_findings": []})
        changes = [(e["source"], e["actor"], e["kind"], e["text"]) for e in self.events(after=before)["events"]]
        self.assertEqual(changes, [
            ("person", "Ana Silva", "command", "changed borrow_check.csv line 3 in practice"),
            ("person", "Ana Silva", "command", "wrote the answer key for lab_day: 0 expected findings")])
        before = self.events()["next"]
        # none of these writes an event: they only read
        for path in ("/api/meta", "/api/runs/lab_day", "/api/agent", "/api/handover"):
            self.get(path)
        self.assertEqual(self.events()["next"], before)

    def test_a_refused_command_is_not_an_event(self):
        self.post("/api/runs/lab_day/cite")
        self.post("/api/runs/lab_day/engine", {"until": 9})
        self.post("/api/runs/lab_day/approvals", {"draft": "x.md", "by": "", "decision": "approved"})
        self.assertEqual(self.events()["events"], [])

    def test_asking_again_with_next_gives_only_what_is_new(self):
        self.run_day(until=1)
        first = self.events()
        self.run_day(until=2)
        self.run_day(until=3)
        again = self.events(first["next"])
        self.assertEqual([e["text"] for e in again["events"]], ["ran steps 1 to 2 for lab_day", "ran steps 1 to 3 for lab_day"])
        self.assertEqual(again["next"], 4)
        self.assertEqual(self.events(again["next"]), {"events": [], "next": 4})
        self.assertEqual([e["seq"] for e in self.events(0)["events"]], [1, 2, 3])

    def test_a_cursor_from_before_a_restart_gets_everything_again(self):
        self.run_day(until=1)
        self.assertEqual(len(self.events(500)["events"]), 1)
        self.assertEqual(len(self.events(-3)["events"]), 1)
        self.assertEqual(self.get("/api/activity").json["next"], 2)

    def test_a_bad_cursor_is_refused(self):
        for after in ("x", "1.5", "1e3", "--1"):
            self.assertEqual(self.get("/api/activity?after=" + after).status, 400, after)

    def test_the_feed_keeps_the_last_2000_events_and_numbers_go_on(self):
        for _ in range(2005):
            self.app.store.add("engine", "engine", "command", "ran")
        page = self.events()
        self.assertEqual(len(page["events"]), 2000)
        self.assertEqual((page["events"][0]["seq"], page["events"][-1]["seq"], page["next"]), (6, 2005, 2006))

    def test_no_event_names_this_machine(self):
        self.app.store.add("agent", "agent", "command", "ran cat %s/agent.json in %s" % (self.repo, self.repo),
                           detail="Path was: %s/inputs" % self.repo)
        text = json.dumps(self.events())
        self.assertNoMachinePaths(text, "the feed")
        self.assertIn("agent.json", text)


class HookLog(ServerCase):
    """The guard hook appends a line to runs/.activity.jsonl for every call. The server turns each into an event."""

    def log(self):
        return self.repo / "runs" / ".activity.jsonl"

    def append(self, *records, raw=None):
        self.log().parent.mkdir(exist_ok=True)
        with open(str(self.log()), "ab") as handle:
            for record in records:
                handle.write((json.dumps(record) + "\n").encode("utf-8"))
            if raw:
                handle.write(raw)

    def hook_events(self):
        return [e for e in self.get("/api/activity").json["events"] if e["source"] == "hook"]

    def test_lines_the_hook_wrote_become_events_in_plain_words(self):
        self.append(
            {"ts": "2026-11-17T10:00:00Z", "session": "s1", "tool": "Bash", "summary": "python3 -m premarket run lab_day", "blocked": False, "reason": None, "agent": None},
            {"ts": "2026-11-17T10:00:01Z", "session": "s1", "tool": "Read", "summary": "runs/lab_day/evidence.json", "path": "runs/lab_day/evidence.json", "blocked": False, "reason": None, "agent": None},
            {"ts": "2026-11-17T10:00:02Z", "session": "s1", "tool": "Grep", "summary": "UBS", "pattern": "UBS", "path": "inputs", "blocked": False, "reason": None, "agent": "prices-positions", "agent_type": "prices-positions"},
            {"ts": "2026-11-17T10:00:03Z", "session": "s1", "tool": "Write", "summary": "runs/lab_day/findings.json", "path": "runs/lab_day/findings.json", "blocked": False, "reason": None, "agent": None},
            {"ts": "2026-11-17T10:00:04Z", "session": "s1", "tool": "Agent", "summary": "handed work to prices-positions", "subagent_type": "prices-positions", "description": "look into borrow", "blocked": False, "reason": None, "agent": None},
            {"ts": "2026-11-17T10:00:05Z", "session": "s1", "tool": "Bash", "summary": "curl example.com", "blocked": True, "reason": "only the engine commands may run: no.", "agent": None})
        events = wait_for(lambda: len(self.hook_events()) == 6 and self.hook_events())
        self.assertEqual([(e["kind"], e["text"]) for e in events], [
            ("command", "ran python3 -m premarket run lab_day"), ("read", "read runs/lab_day/evidence.json"),
            ("search", 'searched for "UBS" in inputs'), ("write", "wrote runs/lab_day/findings.json"),
            ("delegate", "handed work to prices-positions"), ("blocked", "was blocked from running curl example.com")])
        self.assertEqual([e["actor"] for e in events], ["agent", "agent", "prices-positions", "agent", "agent", "agent"])
        self.assertEqual([e["blocked"] for e in events], [False] * 5 + [True])
        self.assertEqual(events[5]["detail"], "only the engine commands may run: no.")
        self.assertEqual(events[4]["detail"], "look into borrow")
        self.assertEqual([e["scenario"] for e in events], ["lab_day", "lab_day", None, "lab_day", None, None])
        self.assertEqual(events[0]["ts"], "2026-11-17T10:00:00Z")
        self.assertEqual(events[0]["session"], "s1")
        for event in events:
            self.assertTrue(set(EVENT_KEYS) <= set(event))

    def test_a_line_is_taken_only_once_it_is_complete(self):
        self.append(raw=b'{"tool": "Bash", "summary": "python3 -m premarket steps", "blocked": fal')
        time.sleep(0.4)
        self.assertEqual(self.hook_events(), [])
        with open(str(self.log()), "ab") as handle:
            handle.write(b'se}\n')
        self.assertEqual(len(wait_for(lambda: self.hook_events())), 1)

    def test_lines_that_are_not_events_are_skipped(self):
        self.append(raw=b'not json\n[1,2]\n"text"\n\n{"tool": 5, "summary": 7}\n\xff\xfe\n')
        self.append({"tool": "Bash", "summary": "python3 -m premarket steps", "blocked": False})
        events = wait_for(lambda: [e for e in self.hook_events() if "steps" in e["text"]])
        self.assertEqual(len(events), 1)
        self.assertEqual(self.get("/api/meta").status, 200)

    def test_the_log_can_vanish_and_come_back_and_the_server_keeps_going(self):
        self.append({"tool": "Bash", "summary": "python3 -m premarket steps", "blocked": False})
        wait_for(lambda: len(self.hook_events()) == 1)
        shutil.rmtree(str(self.repo / "runs"))                      # `lab workshop --yes` clears runs/ like this
        time.sleep(0.4)
        self.assertEqual(self.get("/api/runs/lab_day").status, 200)
        self.assertEqual(self.get("/api/activity").status, 200)
        self.append({"tool": "Bash", "summary": "python3 -m premarket checks", "blocked": False})   # a new file, a new life
        self.assertTrue(wait_for(lambda: any("checks" in e["text"] for e in self.hook_events())))
        with open(str(self.log()), "wb") as handle:                  # cut short: the file is smaller than what was read
            handle.write(json.dumps({"tool": "Bash", "summary": "python3 -m premarket usage", "blocked": False}).encode() + b"\n")
        self.assertTrue(wait_for(lambda: any("usage" in e["text"] for e in self.hook_events())))
        self.log().unlink()
        time.sleep(0.4)
        self.assertEqual(self.get("/api/activity").status, 200)

    def test_a_log_that_is_not_a_file_is_ignored(self):
        (self.repo / "runs").mkdir(exist_ok=True)
        self.log().mkdir()
        time.sleep(0.4)
        self.assertEqual(self.get("/api/activity").status, 200)

    def test_an_old_log_is_read_when_the_app_starts_and_a_huge_one_only_from_its_end(self):
        (self.repo / "runs").mkdir(exist_ok=True)
        with open(str(self.log()), "w", encoding="utf-8") as handle:
            for number in range(3000):
                handle.write(json.dumps({"tool": "Bash", "summary": "python3 -m premarket run lab_day --until %d" % (number % 6 + 1),
                                         "blocked": False}) + "\n")
        self.start_server()
        events = self.get("/api/activity").json["events"]
        self.assertTrue(100 < len(events) < 3000, len(events))
        self.assertTrue(all(e["source"] == "hook" for e in events))
        self.assertTrue(events[0]["text"].startswith("ran python3"))   # never a line cut in half

    def test_nothing_the_hook_logged_can_show_a_path_of_this_machine(self):
        self.append({"tool": "Bash", "summary": "cat %s/agent.json" % self.repo, "blocked": True,
                     "reason": "Command was: cat %s/agent.json" % self.repo, "path": "%s/x" % self.repo})
        events = wait_for(lambda: self.hook_events())
        self.assertNoMachinePaths(json.dumps(events), "the feed")


class Watcher(ServerCase):
    def test_a_change_under_a_day_is_announced_once_with_the_new_version(self):
        stream = Stream(self)
        self.assertTrue(wait_for(lambda: stream.of("agent")))
        self.run_day()
        change = wait_for(lambda: stream.of("change"))
        self.assertEqual(change[0]["scenario"], "lab_day")
        time.sleep(0.5)
        changes = stream.of("change")
        self.assertEqual(len(changes), 1)   # one engine run is one announcement
        self.assertEqual(changes[0]["version"], self.get("/api/runs/lab_day").json["version"])

    def test_a_file_written_by_someone_else_is_noticed_too(self):
        self.run_day()
        self.settle()
        stream = Stream(self)
        self.assertTrue(wait_for(lambda: stream.of("agent")))
        version = self.get("/api/runs/lab_day").json["version"]
        self.write_findings()
        change = wait_for(lambda: stream.of("change"))
        self.assertNotEqual(change[-1]["version"], version)
        self.assertEqual(change[-1]["version"], self.get("/api/runs/lab_day").json["version"])
        self.assertEqual(self.get("/api/runs/lab_day?version=" + version).json["steps"][6]["status"], "done")

    def test_a_burst_of_writes_is_a_few_announcements_and_the_last_is_current(self):
        self.run_day()
        self.settle()
        stream = Stream(self)
        self.assertTrue(wait_for(lambda: stream.of("agent")))
        for number in range(12):
            (self.repo / "runs/lab_day/notes.txt").write_text("x" * (number + 1))
            time.sleep(0.02)
        wait_for(lambda: stream.of("change"))
        time.sleep(0.6)
        changes = stream.of("change")
        self.assertLessEqual(len(changes), 4)
        self.assertEqual(changes[-1]["version"], self.get("/api/runs/lab_day").json["version"])

    def test_a_page_that_read_a_run_is_told_when_it_goes_even_if_it_goes_at_once(self):
        self.run_day()
        stream = Stream(self)
        self.assertTrue(wait_for(lambda: stream.of("agent")))
        version = self.get("/api/runs/lab_day").json["version"]   # a page reads the run
        shutil.rmtree(str(self.repo / "runs/lab_day"))             # and it is gone before the watcher looks again
        changes = wait_for(lambda: [c for c in stream.of("change") if c["version"] == EMPTY])
        self.assertTrue(changes)
        self.assertNotEqual(version, EMPTY)

    def test_a_removed_run_is_announced_and_has_the_empty_version(self):
        self.run_day()
        self.settle()
        stream = Stream(self)
        self.assertTrue(wait_for(lambda: stream.of("agent")))
        shutil.rmtree(str(self.repo / "runs/lab_day"))
        change = wait_for(lambda: stream.of("change"))
        self.assertEqual(change[-1], {"scenario": "lab_day", "version": EMPTY})
        self.assertEqual(self.get("/api/runs/lab_day").json["version"], EMPTY)

    def test_the_whole_runs_folder_can_go_while_it_watches(self):
        self.run_day()
        self.settle()
        stream = Stream(self)
        self.assertTrue(wait_for(lambda: stream.of("agent")))
        shutil.rmtree(str(self.repo / "runs"))
        self.assertTrue(wait_for(lambda: stream.of("change")))
        self.run_day()
        self.assertTrue(wait_for(lambda: len(stream.of("change")) >= 2))
        self.assertEqual(self.get("/api/runs/lab_day").status, 200)

    def test_the_version_is_a_short_text_of_the_files_and_not_of_their_names_alone(self):
        folder = self.repo / "runs" / "lab_day"
        folder.mkdir(parents=True)
        empty = run_version(self.repo / "runs", "lab_day")
        self.assertEqual(empty, EMPTY)
        (folder / "a.txt").write_text("1")
        one = run_version(self.repo / "runs", "lab_day")
        (folder / "a.txt").write_text("22")
        two = run_version(self.repo / "runs", "lab_day")
        (folder / ".tmp-x").write_text("being written")
        self.assertEqual(run_version(self.repo / "runs", "lab_day"), two)   # a file being written does not count
        self.assertEqual(len({empty, one, two}), 3)
        self.assertEqual(len(one), 12)


class Live(ServerCase):
    def test_the_stream_is_server_sent_events_with_no_cors_and_starts_with_the_agent(self):
        stream = Stream(self)
        self.assertEqual(stream.response.status, 200)
        headers = {key.lower(): value for key, value in stream.response.getheaders()}
        self.assertTrue(headers["content-type"].startswith("text/event-stream"))
        self.assertEqual(headers["cache-control"], "no-store")
        self.assertFalse([key for key in headers if key.startswith("access-control-")])
        first = wait_for(lambda: stream.of("agent"))
        self.assertEqual(first[0], self.get("/api/agent").json)

    def test_an_engine_run_sends_an_activity_event_and_a_change_event(self):
        stream = Stream(self)
        wait_for(lambda: stream.of("agent"))
        self.run_day()
        activity = wait_for(lambda: stream.of("activity"))
        self.assertEqual(activity[0]["text"], "ran steps 1 to 6 for lab_day")
        self.assertEqual(stream.events[1][2], str(activity[0]["seq"]))   # the event id is the feed number
        self.assertEqual(wait_for(lambda: stream.of("change"))[0]["scenario"], "lab_day")

    def test_a_comment_line_comes_every_so_often_to_keep_the_line_open(self):
        with mock.patch.object(handler_module, "KEEP_ALIVE_EVERY", 0.3):
            stream = Stream(self)
            self.assertTrue(wait_for(lambda: stream.comments, timeout=10))
        self.assertTrue(stream.comments[0].startswith(": "))

    def test_a_page_that_reconnects_is_told_what_it_missed(self):
        self.run_day(until=1)
        self.run_day(until=2)
        self.run_day(until=3)
        stream = Stream(self, headers={"Last-Event-ID": "1"})
        events = wait_for(lambda: len(stream.of("activity")) >= 2 and stream.of("activity"))
        self.assertEqual([e["seq"] for e in events], [2, 3])

    def test_every_open_page_hears_the_same_events(self):
        first, second = Stream(self), Stream(self)
        wait_for(lambda: first.of("agent") and second.of("agent"))
        self.run_day(until=2)
        self.assertEqual(wait_for(lambda: first.of("activity"))[0]["seq"], wait_for(lambda: second.of("activity"))[0]["seq"])

    def test_a_page_that_goes_away_does_not_hurt_the_others(self):
        gone, stays = Stream(self), Stream(self)
        wait_for(lambda: gone.of("agent") and stays.of("agent"))
        gone.close()
        for _ in range(3):
            self.run_day(until=1)
        self.assertEqual(len(wait_for(lambda: len(stays.of("activity")) == 3 and stays.of("activity"))), 3)

    def test_the_stream_ends_when_the_server_stops(self):
        stream = Stream(self)
        wait_for(lambda: stream.of("agent"))
        started = time.monotonic()
        self.running.stop()
        self.assertTrue(stream.closed.wait(10))
        self.assertLess(time.monotonic() - started, 5)

    def test_a_page_too_slow_to_keep_up_is_dropped_not_waited_for(self):
        from premarket.practice.activity import Bus
        bus = Bus()
        slow = bus.subscribe()
        for number in range(600):
            bus.publish("change", {"n": number})
        self.assertTrue(slow.closed)
        self.assertEqual(bus.count(), 0)


class TheStreamHelperSaysWhyItEnded(unittest.TestCase):
    """`Stream` is what the tests listen with. A stream that ended because of what the server sent says so: a malformed event is not a quiet end."""

    def serve(self, body):
        """A server on a free port that answers every GET with `body` as an event stream, and then closes. Sets `self.port`."""
        class Answer(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                return None

        server = ThreadingHTTPServer(("127.0.0.1", 0), Answer)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 10)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.port = server.server_address[1]

    def heard(self, body):
        self.serve(body)
        stream = Stream(self)
        self.assertTrue(stream.closed.wait(10))
        return stream

    def test_a_malformed_event_is_seen_as_one_and_a_clean_end_is_not(self):
        good = b'event: ping\ndata: {"n": 1}\n\n'
        stream = self.heard(good + b"event: change\ndata: {not json\n\n" + good)
        self.assertEqual(stream.events, [("ping", {"n": 1}, None)])
        self.assertIsInstance(stream.ended_by, json.JSONDecodeError)
        stream = self.heard(good)
        self.assertEqual(stream.events, [("ping", {"n": 1}, None)])
        self.assertIsNone(stream.ended_by)


if __name__ == "__main__":
    unittest.main()
