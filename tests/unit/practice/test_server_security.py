"""The rules every request passes: Host, token, content type, Origin, no CORS, safe paths, plain errors."""
from __future__ import annotations

import json
import os
import re
import signal
import socket
import subprocess
import sys
import unittest
import urllib.parse
from unittest import mock

import support
from premarket.practice import port_is_free
from server_support import ServerCase, copy_of_the_repo, use_stderr_quietly


class Host(ServerCase):
    def test_only_this_servers_own_address_is_answered(self):
        for host in ("127.0.0.1:%d", "localhost:%d", "LOCALHOST:%d"):
            answer = self.raw_request("GET", "/api/meta", host=host % self.port)
            self.assertEqual(answer.status, 200, host)
        for host in ("evil.example", "evil.example:%d" % self.port, "127.0.0.1", "127.0.0.1:1", "localhost",
                     "127.0.0.1.evil.example:%d" % self.port, "0.0.0.0:%d" % self.port, "[::1]:%d" % self.port, "", None):
            answer = self.raw_request("GET", "/api/meta", host=host)
            self.assertEqual(answer.status, 403, host)
            self.assertEqual(answer.error["code"], "bad_host")
            self.assertIn("http://127.0.0.1:%d" % self.port, answer.error["message"])

    def test_the_page_and_the_stream_check_the_host_too(self):
        for path in ("/", "/api/events", "/api/session", "/assets/x.js"):
            self.assertEqual(self.raw_request("GET", path, host="evil.example").status, 403, path)

    def test_a_changing_request_with_a_good_token_still_needs_the_host(self):
        headers = {"Content-Type": "application/json", "X-App-Token": self.app.token}
        answer = self.raw_request("POST", "/api/runs/lab_day/engine", headers, b"{}", host="evil.example")
        self.assertEqual(answer.status, 403)
        self.assertFalse((self.repo / "runs" / "lab_day").exists())

    def test_the_server_is_bound_to_loopback_only(self):
        self.assertEqual(self.running.server.server_address[0], "127.0.0.1")


class TokenTypeAndOrigin(ServerCase):
    CHANGES = (("POST", "/api/runs/lab_day/engine", {}), ("POST", "/api/runs/lab_day/cite", {}),
               ("POST", "/api/runs/lab_day/recheck", {}), ("POST", "/api/runs/lab_day/score", {}),
               ("POST", "/api/runs/lab_day/approvals", {"draft": "x.md", "by": "Ana", "decision": "approved"}),
               ("PUT", "/api/scenarios/practice/cell", {}), ("POST", "/api/scenarios/practice/reset", {}),
               ("POST", "/api/agent/start", {}), ("POST", "/api/handover", {}),
               ("PUT", "/api/answer-key/lab_day", {"expected_findings": []}))

    def snapshot(self):
        return sorted(str(path.relative_to(self.repo)) for path in self.repo.rglob("*")
                      if path.is_file() and "premarket" not in path.parts[len(self.repo.parts):][:1])

    def test_no_token_or_a_wrong_token_changes_nothing(self):
        before = self.snapshot()
        card = (self.repo / "agent.json").read_bytes()
        for method, path, body in self.CHANGES:
            for token in (False, "wrong", "", self.app.token[:-1], self.app.token + "x"):
                answer = self.api(method, path, body, token=token)
                self.assertEqual(answer.status, 403, (method, path, token))
                self.assertEqual(answer.error["code"], "bad_token")
        self.assertEqual(self.snapshot(), before)
        self.assertEqual((self.repo / "agent.json").read_bytes(), card)

    def test_every_change_needs_a_json_content_type(self):
        for method, path, body in self.CHANGES:
            for content_type in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data", "", None,
                                 "application/jsonp", "text/json"):
                answer = self.api(method, path, body, content_type=content_type)
                self.assertEqual(answer.status, 400, (method, path, content_type))
                self.assertEqual(answer.error["code"], "bad_content_type")
        self.assertFalse((self.repo / "runs" / "lab_day").exists())

    def test_a_json_content_type_with_a_charset_is_fine(self):
        answer = self.post("/api/runs/lab_day/engine", {"until": 1}, content_type="application/json; charset=utf-8")
        self.assertEqual(answer.status, 200, answer.text)

    def test_the_token_is_checked_before_anything_else_about_the_body(self):
        answer = self.api("POST", "/api/runs/lab_day/engine", token=False, raw=b"not json at all")
        self.assertEqual(answer.status, 403)

    def test_a_request_from_another_site_is_refused(self):
        for origin in ("https://evil.example", "http://evil.example:%d" % self.port, "null",
                       "http://127.0.0.1:%d.evil.example" % self.port, "http://127.0.0.1", "https://127.0.0.1:%d" % self.port,
                       "http://localhost:1", "file://"):
            answer = self.post("/api/runs/lab_day/engine", {}, headers={"Origin": origin})
            self.assertEqual(answer.status, 403, origin)
            self.assertEqual(answer.error["code"], "bad_origin")
        answer = self.post("/api/runs/lab_day/engine", {}, headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(answer.status, 403)
        self.assertFalse((self.repo / "runs" / "lab_day").exists())

    def test_this_servers_own_origin_or_none_is_fine(self):
        for origin in (None, "http://127.0.0.1:%d" % self.port, "http://localhost:%d" % self.port):
            headers = {"Origin": origin} if origin else {}
            self.assertEqual(self.post("/api/runs/lab_day/engine", {"until": 1}, headers=headers).status, 200, origin)

    def test_the_session_token_is_given_to_this_server_only(self):
        answer = self.get("/api/session")
        self.assertEqual(answer.json, {"token": self.app.token})
        self.assertGreaterEqual(len(self.app.token), 32)
        for origin in ("https://evil.example", "null"):
            self.assertEqual(self.get("/api/session", headers={"Origin": origin}).status, 403)
        self.assertEqual(self.get("/api/session", headers={"Origin": self.base}).status, 200)
        self.assertEqual(self.get("/api/session", headers={"Sec-Fetch-Site": "cross-site"}).status, 403)

    def test_the_token_is_new_for_every_launch(self):
        other = copy_of_the_repo(self.tmp / "second")
        from premarket.practice import create_server
        second = create_server(other, 0).start()
        self.addCleanup(second.stop)
        self.assertNotEqual(second.app.token, self.app.token)


class NoCors(ServerCase):
    def test_no_answer_carries_a_cors_header_and_a_preflight_gets_nothing(self):
        answers = [self.get("/api/meta"), self.get("/"), self.get("/api/nothing"), self.post("/api/runs/lab_day/engine", {}),
                   self.post("/api/runs/lab_day/engine", {}, token=False), self.api("OPTIONS", "/api/meta"),
                   self.api("OPTIONS", "/api/runs/lab_day/engine", headers={
                       "Origin": "https://evil.example", "Access-Control-Request-Method": "POST",
                       "Access-Control-Request-Headers": "content-type,x-app-token"}),
                   self.get("/api/meta", headers={"Origin": "https://evil.example"})]
        for answer in answers:
            names = [name.lower() for name in answer.headers]
            self.assertFalse([name for name in names if name.startswith("access-control-")], answer.headers)
        self.assertEqual(answers[5].status, 405)
        self.assertEqual(answers[6].status, 405)

    def test_answers_are_not_cached_and_are_not_sniffed_or_framed(self):
        for path in ("/api/meta", "/"):
            headers = {key.lower(): value for key, value in self.get(path).headers.items()}
            self.assertEqual(headers["cache-control"], "no-store")
            self.assertEqual(headers["x-content-type-options"], "nosniff")
            self.assertEqual(headers["x-frame-options"], "DENY")
            self.assertNotIn("python", headers.get("server", "").lower())


class Paths(ServerCase):
    BAD_DAYS = ("..", "%2e%2e", "a%2Fb", "..%2Fruns", "lab_day%00", "lab day", "lab_day.", "lab-day", "L%C3%81B", "x" * 65,
                "%2e%2e%2f%2e%2e%2fetc", ".hidden", "lab_day%0A", "")

    def test_a_day_name_is_letters_digits_and_underscores_only(self):
        canary = self.tmp / "outside.txt"
        canary.write_text("keep", encoding="utf-8")
        for day in self.BAD_DAYS:
            for method, path, body in (("GET", "/api/scenarios/%s/files", None), ("GET", "/api/scenarios/%s/file?path=a.csv", None),
                                       ("GET", "/api/runs/%s", None), ("POST", "/api/runs/%s/engine", {}),
                                       ("POST", "/api/runs/%s/cite", {}), ("POST", "/api/runs/%s/recheck", {}),
                                       ("POST", "/api/runs/%s/score", {}), ("GET", "/api/answer-key/%s", None),
                                       ("PUT", "/api/scenarios/%s/cell", {"path": "a.csv", "line": 2, "column": "a", "value": ""}),
                                       ("POST", "/api/scenarios/%s/reset", {"by": "Ana Silva"}),
                                       ("POST", "/api/runs/%s/approvals", {"draft": "a.md", "by": "Ana", "decision": "approved"})):
                shown = path % urllib.parse.quote(day, safe="%")
                answer = self.api(method, shown, body)
                self.assertIn(answer.status, (400, 404), (method, shown, answer.status))
                self.assertIn("error", answer.json)
        self.assertEqual(canary.read_text(encoding="utf-8"), "keep")
        self.assertTrue((self.repo / "agent.json").is_file())
        self.assertTrue((self.repo / "inputs" / "lab_day").is_dir())

    def test_a_day_that_does_not_exist_is_not_found(self):
        for path in ("/api/scenarios/nope/files", "/api/runs/nope"):
            answer = self.get(path)
            self.assertEqual(answer.status, 404, path)
            self.assertEqual(answer.error["code"], "day_not_found")
        self.assertEqual(self.post("/api/runs/nope/engine", {}).status, 404)

    def test_a_file_path_must_be_one_the_listing_gave(self):
        agent_card = (self.repo / "agent.json").read_text(encoding="utf-8")
        for path in ("../agent.json", "../../agent.json", "context/../../agent.json", "/etc/passwd", "./borrow_check.csv",
                     str(self.repo / "agent.json"), str(self.repo / "inputs/lab_day/borrow_check.csv"), "borrow_check.csv/",
                     "borrow_check.csv\x00.txt", "BORROW_CHECK.CSV", "borrow_check.csv ", ".based_on", "context", "context/",
                     "..\\agent.json", "%2e%2e/agent.json", "context//handover.md", "", "inputs/lab_day/borrow_check.csv"):
            answer = self.get("/api/scenarios/lab_day/file?path=" + urllib.parse.quote(path, safe=""))
            self.assertEqual(answer.status, 404 if path else 400, repr(path))
            self.assertNotIn("Execution desk", answer.text)
            self.assertNotIn(agent_card[:30], answer.text)
        self.assertEqual(self.get("/api/scenarios/lab_day/file").status, 400)
        self.assertEqual(self.get("/api/scenarios/lab_day/file?path=borrow_check.csv").status, 200)

    def test_a_cell_path_must_be_one_the_listing_gave_too(self):
        before = (self.repo / "agent.json").read_bytes()
        for path in ("../../agent.json", "/etc/passwd", "context/../../../agent.json", "agent.json", "context/handover.md", ""):
            answer = self.put("/api/scenarios/practice/cell", {"by": "Ana Silva", "path": path, "line": 2, "column": "x", "value": "y"})
            self.assertIn(answer.status, (400, 403, 404), path)
        self.assertEqual((self.repo / "agent.json").read_bytes(), before)

    def test_unknown_and_wrong_method_paths_answer_in_the_error_shape(self):
        for method, path in (("GET", "/api/nothing"), ("GET", "/api/"), ("GET", "/api"), ("GET", "/api/runs/lab_day/engine"),
                             ("PUT", "/api/meta"), ("DELETE", "/api/meta"), ("POST", "/api/meta"), ("PATCH", "/api/meta"),
                             ("DELETE", "/api/runs/lab_day"), ("GET", "/api/course"), ("GET", "/api/lab"), ("GET", "/api/usage"),
                             ("GET", "/api/faults"), ("POST", "/api/scenarios"), ("PUT", "/api/card")):
            answer = self.api(method, path, {} if method != "GET" else None)
            self.assertIn(answer.status, (404, 405), (method, path))
            self.assertEqual(sorted(answer.json), ["error"])
            self.assertEqual(sorted(answer.error), ["code", "message"])


class Bodies(ServerCase):
    def test_a_body_that_is_not_json_or_not_an_object_is_refused_in_plain_words(self):
        for raw in (b"{not json", b"\xff\xfe", b'"text"', b"[1,2]", b"42", b"null"):
            answer = self.api("POST", "/api/runs/lab_day/approvals", raw=raw)
            self.assertEqual(answer.status, 400, raw)
            self.assertNotIn("Traceback", answer.text)
        self.assertEqual(self.api("PUT", "/api/answer-key/lab_day", raw=b"[1]").status, 400)

    def test_a_body_that_is_too_big_is_refused(self):
        answer = self.api("POST", "/api/runs/lab_day/approvals", raw=b'{"draft": "' + b"x" * (1024 * 1024 + 10) + b'"}')
        self.assertEqual(answer.status, 400)
        self.assertEqual(answer.error["code"], "body_too_big")

    def test_a_body_sent_in_chunks_is_refused(self):
        answer = self.raw_request("POST", "/api/runs/lab_day/approvals", {"Content-Type": "application/json", "X-App-Token": self.app.token,
                                                              "Transfer-Encoding": "chunked"}, None)
        self.assertEqual(answer.status, 400)

    def test_an_endpoint_without_a_body_takes_an_empty_one(self):
        answer = self.api("POST", "/api/handover")
        self.assertEqual(answer.status, 200)


class Json(unittest.TestCase):
    def test_a_number_that_is_not_a_number_never_reaches_a_page(self):
        from premarket.practice.common import to_json
        text = to_json({"a": float("nan"), "b": [float("inf"), 1.5], "c": {"d": float("-inf")}})
        self.assertEqual(json.loads(text), {"a": None, "b": [None, 1.5], "c": {"d": None}})


class PlainErrors(ServerCase):
    def test_a_bug_never_shows_a_stack_trace_or_a_path(self):
        sink = use_stderr_quietly(self)
        with mock.patch("premarket.practice.keep.meta", side_effect=RuntimeError("boom in %s" % self.repo)):
            answer = self.get("/api/meta")
        self.assertEqual(answer.status, 500)
        self.assertEqual(answer.error["code"], "internal")
        self.assertNotIn("Traceback", answer.text)
        self.assertNotIn("boom", answer.text)
        self.assertNoMachinePaths(answer.text)
        self.assertIn("boom", sink.getvalue())   # the details go to the terminal
        self.assertEqual(self.get("/api/meta").status, 200)   # and the server carries on

    def test_every_refusal_has_a_code_and_one_plain_sentence(self):
        samples = [self.get("/api/runs/nope"), self.post("/api/runs/lab_day/engine", {}, token=False),
                   self.post("/api/runs/lab_day/cite", {}), self.put("/api/scenarios/lab_day/cell", {"by": "Ana Silva"}),
                   self.post("/api/scenarios/lab_day/reset", {"by": "Ana Silva"}),
                   self.post("/api/agent/start", {"scenario": "lab_day"}), self.get("/api/answer-key/lab_day")]
        for answer in samples:
            error = answer.error
            self.assertRegex(error["code"], r"^[a-z0-9_]+$")
            self.assertTrue(error["message"].endswith("."), error)
            for bad in ("—", ";", "Traceback", "Error:", "Exception"):
                self.assertNotIn(bad, error["message"])
            self.assertNoMachinePaths(error["message"])


class CommandLine(unittest.TestCase):
    def setUp(self):
        import shutil
        import tempfile
        from pathlib import Path
        self.tmp = Path(tempfile.mkdtemp(prefix="premarket_cli_"))
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.repo = copy_of_the_repo(self.tmp / "repo")
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PREMARKET_ACTIVITY="off")
        self.env.pop("PYTHONPATH", None)

    def start(self, *extra, root=True):
        process = subprocess.Popen([sys.executable, "-m", "premarket", "app", "--no-open"] + (["--root", str(self.repo)] if root else [])
                                   + list(extra),
                                   cwd=str(self.repo), env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(process.stderr.close)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.kill)
        return process

    def test_it_prints_one_line_with_the_address_and_serves_until_stopped(self):
        process = self.start("--port", "0")
        line = process.stdout.readline()
        self.assertRegex(line.strip(), r"^Pre-market agent app: http://localhost:\d+ \(press Ctrl\+C to stop\)$")
        url = line.split()[3]
        import urllib.request
        with urllib.request.urlopen(url + "/api/meta", timeout=20) as reply:
            self.assertEqual(json.loads(reply.read())["app"]["folder"], "repo")
        process.send_signal(signal.SIGINT)
        self.assertEqual(process.wait(timeout=20), 0)
        self.assertEqual(process.stdout.read(), "")   # one line, nothing more
        self.assertFalse((self.repo / "runs").exists() and list((self.repo / "runs").iterdir()))

    def test_without_a_root_it_serves_the_folder_it_is_started_in(self):
        process = self.start("--port", "0", root=False)
        line = process.stdout.readline()
        import urllib.request
        with urllib.request.urlopen(line.split()[3] + "/api/meta", timeout=20) as reply:
            self.assertEqual(json.loads(reply.read())["app"]["folder"], "repo")
        process.send_signal(signal.SIGINT)
        self.assertEqual(process.wait(timeout=20), 0)

    def test_a_plain_kill_ends_the_app_cleanly_and_does_not_leave_claude_code_running(self):
        from server_support import fake_claude, seen_by, wait_for
        program = fake_claude(self.tmp / "bin", [], hold=True)
        self.addCleanup(lambda: (self.tmp / "bin" / "release").write_text("x"))
        self.env["PREMARKET_CLAUDE"] = str(program)
        process = self.start("--port", "0")
        url = process.stdout.readline().split()[3]
        import urllib.request
        token = json.loads(urllib.request.urlopen(url + "/api/session", timeout=20).read())["token"]
        request = urllib.request.Request(url + "/api/agent/start", data=b'{"scenario": "lab_day"}', method="POST",
                                         headers={"Content-Type": "application/json", "X-App-Token": token})
        self.assertEqual(urllib.request.urlopen(request, timeout=20).status, 202)
        pid = wait_for(lambda: (self.tmp / "bin" / "seen.json").exists() and seen_by(program)["pid"], timeout=20)
        self.assertTrue(pid)
        process.send_signal(signal.SIGTERM)
        self.assertEqual(process.wait(timeout=20), 0)
        def gone():
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return True
            return False
        self.assertTrue(wait_for(gone, timeout=10))

    def test_a_port_that_is_taken_is_said_in_one_sentence_and_the_exit_is_not_zero(self):
        with socket.socket() as taken:
            taken.bind(("127.0.0.1", 0))
            taken.listen(1)
            port = taken.getsockname()[1]
            process = self.start("--port", str(port))
            out, err = process.communicate(timeout=30)
        self.assertNotEqual(process.returncode, 0)
        self.assertEqual(out, "")
        self.assertEqual(err.strip(), "Port %d is already in use. Close the other program, or pick another port with --port." % port)

    # ---- the port: 8765, then the next free one ---------------------------------------------------------------
    # A test cannot count on 8765 to 8785 being free on a machine, so the run is started with a stand-in default port
    # that the test holds busy, and a short range after it.
    DRIVER = ("import sys; import premarket.practice as s; s.DEFAULT_PORT = int(sys.argv[1]); s.FALLBACK_COUNT = int(sys.argv[2]); "
              "from premarket.__main__ import entry; sys.exit(entry(sys.argv[3:]))")

    def start_with_default(self, default, count, *extra):
        process = subprocess.Popen([sys.executable, "-c", self.DRIVER, str(default), str(count), "app", "--no-open",
                                    "--root", str(self.repo)] + list(extra),
                                   cwd=str(self.repo), env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(process.stderr.close)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.kill)
        return process

    def hold_two_neighbouring_ports(self):
        """Two sockets listening on ports next to each other. Returns the first port."""
        for _ in range(50):
            first, second = socket.socket(), socket.socket()
            try:
                first.bind(("127.0.0.1", 0))
                first.listen(1)
                second.bind(("127.0.0.1", first.getsockname()[1] + 1))
                second.listen(1)
            except (OSError, OverflowError):
                first.close()
                second.close()
                continue
            self.addCleanup(first.close)
            self.addCleanup(second.close)
            return first.getsockname()[1]
        self.skipTest("no two free ports next to each other on this machine")

    def stop(self, process):
        process.send_signal(signal.SIGINT)
        self.assertEqual(process.wait(timeout=20), 0)

    def test_the_fallback_ports_are_the_twenty_after_the_default(self):
        from premarket import practice as server
        self.assertEqual(list(server.fallback_ports()), list(range(8766, 8786)))
        self.assertEqual(list(server.fallback_ports(65530)), list(range(65531, 65536)))
        self.assertEqual(list(server.fallback_ports(65535)), [])

    def test_a_busy_default_port_moves_the_app_to_the_next_free_one_and_says_so_in_one_line(self):
        import urllib.request
        taken = self.hold_two_neighbouring_ports()
        process = self.start_with_default(taken, 20)
        line = process.stdout.readline().strip()
        found = re.match(r"^Pre-market agent app: http://localhost:(\d+) \(press Ctrl\+C to stop\)$", line)
        self.assertTrue(found, line)
        port = int(found.group(1))
        self.assertTrue(taken + 2 <= port <= taken + 20, port)
        self.assertEqual(process.stderr.readline().strip(), "Port %d is busy, so the app is on http://localhost:%d" % (taken, port))
        for between in range(taken + 2, port):
            self.assertFalse(port_is_free(between), "it skipped a free port")
        for host in ("localhost", "127.0.0.1"):   # the server is on the loopback address and answers to both names
            with urllib.request.urlopen("http://%s:%d/api/meta" % (host, port), timeout=20) as reply:
                self.assertEqual(reply.status, 200)
        self.stop(process)
        self.assertEqual(process.stdout.read(), "")
        self.assertEqual(process.stderr.read(), "")

    def test_a_free_default_port_is_used_and_nothing_is_said_about_it(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            free_port = probe.getsockname()[1]
        process = self.start_with_default(free_port, 20)
        self.assertEqual(process.stdout.readline().strip(),
                         "Pre-market agent app: http://localhost:%d (press Ctrl+C to stop)" % free_port)
        self.stop(process)
        self.assertEqual(process.stderr.read(), "")

    def test_a_port_that_was_asked_for_never_moves_even_when_it_is_the_default(self):
        taken = self.hold_two_neighbouring_ports()
        process = self.start_with_default(taken, 20, "--port", str(taken))
        out, err = process.communicate(timeout=30)
        self.assertNotEqual(process.returncode, 0)
        self.assertEqual(out, "")
        self.assertEqual(err.strip(), "Port %d is already in use. Close the other program, or pick another port with --port." % taken)

    def test_when_every_port_in_the_range_is_busy_it_says_so_in_one_sentence_and_the_exit_is_not_zero(self):
        taken = self.hold_two_neighbouring_ports()
        process = self.start_with_default(taken, 1)   # the range is the default and the one after it: both held
        out, err = process.communicate(timeout=30)
        self.assertNotEqual(process.returncode, 0)
        self.assertEqual(out, "")
        self.assertEqual(err.strip(), "Ports %d to %d are all in use. Close the other program, or pick another port with --port."
                         % (taken, taken + 1))

    def test_a_folder_that_is_not_the_repo_is_refused(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        done = subprocess.run([sys.executable, "-m", "premarket", "app", "--no-open", "--root", str(empty)], cwd=str(self.repo),
                              env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 2)
        self.assertIn("does not look like the pre-market agent folder", done.stderr)

    def test_the_app_cannot_be_started_by_the_agent(self):
        hook = support.REPO_ROOT / ".claude" / "hooks" / "guard.py"
        for command in ("python3 -m premarket app", "python3 -m premarket app --no-open", "python -m premarket app --port 9",
                        "python3 -m premarket app --root /tmp"):
            done = subprocess.run([sys.executable, str(hook)], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}),
                                  env=dict(self.env, CLAUDE_PROJECT_DIR=str(self.repo)), capture_output=True, text=True, timeout=30)
            self.assertEqual(done.returncode, 2, command)


class TheEndpointsAreDocumented(unittest.TestCase):
    """docs/app.md has one row for each route and none for a route that is gone."""

    def test_the_endpoints_table_lists_exactly_the_routes_of_the_server(self):
        from premarket.practice.routes import ROUTES
        served = {(route["method"], route["pattern"].pattern.replace("/api", "", 1).replace("(?P<name>[^/]+)", "{}")) for route in ROUTES}
        guide = (support.REPO_ROOT / "docs" / "app.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| `(GET|POST|PUT|DELETE) (/[^`?]*)(?:\?[^`]*)?` \|", guide, re.M)
        documented = {(method, re.sub(r"\{\w+\}", "{}", path)) for method, path in rows}
        self.assertEqual(documented, served)


if __name__ == "__main__":
    unittest.main()
