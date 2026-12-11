"""`python3 -m desk`, and `python3 -m premarket dashboard` which starts it, as a person starts them: the line it prints, the day it opens
on, the folder it serves, what it refuses, and that Ctrl+C ends it at once even while a request waits on a process it started.
The port tests are in tests/test_launch_ports.py. tests/test_server.py holds the stop signals taking the copy away, a taken port and a day
that is not there.

Every App here is started on a copy of the repo with a temp folder of the test's own (TMPDIR), so its sandbox copy is made where the test
looks for it. It is on port 0, or on a port the system gave the test when the test must name the one it asks for (launch_support
`a_free_port`): never a fixed number, which another test run on this machine may hold, and never 8800, a person's own App."""
from __future__ import annotations

import json
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable
from pathlib import Path
from unittest import mock

import launch_support
import pytest
from deciding_support import ANALYST
from desk_support import PRACTICE, tree
from launch_support import (
    BACKEND,
    REPO_ROOT,
    Programs,
    a_free_port,
    answer_of,
    desk_started,
    ended,
    environment,
    finished,
    folders_in,
    line_of,
    meta_of,
    spawned,
    stop,
    wait_until_ready,
)
from processes_support import save_people
from server_support import wait_for
from stand_in import a_line

from desk.main import serving_on
from desk.settings import SANDBOX

SANDBOX_LINE = r"^Pre-market desk dashboard \(sandbox\): http://127\.0\.0\.1:(\d+) \(press Ctrl\+C to stop\)$"
REAL_LINE = r"^Pre-market desk dashboard \(real\): http://127\.0\.0\.1:(\d+) \(press Ctrl\+C to stop\)$"
GONE_WITHIN = 15.0          # seconds: a Terminal line may wait 10 minutes, and Ctrl+C never waits for it
# The App with the stand-in runner (tests/stand_in.py), its guard allowing the one line given first: the App a test can hold a request in.
HELD_DRIVER = ("import sys; from stand_in import StandIn; from desk.core.context import Options; from desk.main import serve; "
               "sys.exit(serve(sys.argv[2:], options=Options(runner=StandIn(guard_allows=(sys.argv[1],)))))")


def opened_on(programs: Programs, root: Path, temp: Path, *more: str) -> str:
    process = programs.held(desk_started(root, temp, *more))
    line = line_of(process)
    assert re.match(SANDBOX_LINE, line), line
    day: str = meta_of(line)["day"]
    stop(process)
    return day


# ---- the documented ways to start it -------------------------------------------------------------------------------------------------
def served_page_and_version(port: int) -> None:
    """The App answers 200 for the page and for /api/version, and it is the App: its Server header is the App's own."""
    for path in ("/", "/api/version"):
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=30) as reply:
            assert (reply.status, reply.headers["server"]) == (200, "premarket-desk"), path


@pytest.mark.parametrize(("words", "on_the_path"), [
    (("-m", "desk"), True),                         # as an install of app/backend gives it
    (("-m", "premarket", "dashboard"), False),      # from the repo folder, with nothing set by hand
])
def test_the_documented_commands_start_the_app_from_the_repo_folder(own_repo: Path, tmp_path: Path, words: tuple[str, ...],
                                                                    on_the_path: bool) -> None:
    env = environment(tmp_path / "temp", on_the_path=on_the_path)
    if on_the_path:
        env["PYTHONPATH"] = str(BACKEND)       # the App's server alone: the engine comes from the repo folder it is started in
    port = a_free_port()                       # asked for by --port, so the command is seen to pass it on
    process = spawned([sys.executable, *words, "--no-open", "--port", str(port)], own_repo, env)
    try:
        wait_until_ready(process, port)
        served_page_and_version(port)
    finally:
        stop(process)
    assert folders_in(tmp_path / "temp") == []


# ---- Ctrl+C while a request waits on a process ---------------------------------------------------------------------------------------
def processes_naming(mark: str) -> list[str]:
    """The processes of this machine whose command line holds `mark`."""
    listed = subprocess.run(["/bin/ps", "-axo", "pid=,command="], capture_output=True, text=True, check=True).stdout
    return [line for line in listed.splitlines() if mark in line and "/bin/ps" not in line]


def lines_naming(mark: str, app: int) -> list[str]:
    """The processes whose command line holds `mark`, but the App's own (`app`, its pid): the App is told the line it lets through, so
    its own command line holds the mark too, and only the line's process says the line began."""
    return [line for line in processes_naming(mark) if int(line.split()[0]) != app]


def held_line(port: int, token: str, line: str, answered: list[int]) -> None:
    """Type a line in the Terminal as the page does, and note the status it was answered with."""
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/terminal", method="POST",
                                     data=json.dumps({"day": PRACTICE, "line": line, "by": ANALYST}).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "X-App-Token": token})
    try:
        with urllib.request.urlopen(request, timeout=120) as reply:
            answered.append(reply.status)
    except (urllib.error.URLError, OSError):
        answered.append(0)


def test_ctrl_c_stops_a_line_a_request_waits_on_and_the_app_ends_at_once_leaving_nothing(own_repo: Path, tmp_path: Path) -> None:
    save_people(own_repo)
    mark = f"held-{uuid.uuid4().hex}"
    line = a_line("hang", mark)
    env = environment(tmp_path / "temp")
    env["PYTHONPATH"] += f":{BACKEND / 'tests'}"
    port = a_free_port()
    words = [sys.executable, "-c", HELD_DRIVER, line, "--root", str(own_repo), "--port", str(port), "--no-open"]
    process = spawned(words, BACKEND, env)
    answered: list[int] = []
    try:
        wait_until_ready(process, port)
        token = answer_of(f"http://127.0.0.1:{port}/api/session")["token"]
        threading.Thread(target=held_line, args=(port, token, line, answered), daemon=True).start()
        assert wait_for(lambda: bool(lines_naming(mark, process.pid)), timeout=30), "the line never began"
        began = time.monotonic()
        process.send_signal(signal.SIGINT)
        try:
            process.wait(timeout=GONE_WITHIN)
        except subprocess.TimeoutExpired:
            pytest.fail(f"Ctrl+C did not end the App within {GONE_WITHIN:.0f} seconds while a request waited on its line.")
        assert process.returncode == 0, process.communicate()
        assert time.monotonic() - began < GONE_WITHIN
        assert wait_for(lambda: not processes_naming(mark), timeout=30), processes_naming(mark)
        assert wait_for(lambda: answered == [200], timeout=30), answered     # the request that waited was answered: its line was stopped
        assert folders_in(tmp_path / "temp") == []
    finally:
        process.kill()
        process.communicate()
        for left in processes_naming(mark):            # a line this test's App started, never another
            subprocess.run(["/bin/kill", "-9", left.split()[0]], check=False)


def test_a_stop_removes_the_sandbox_copy_then_closes_the_socket_and_a_second_stop_is_harmless(repo: Path, tmp_path: Path,
                                                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    """The requests under way are answered first (uvicorn, and the test above), then the App is stopped, so a stop that is interrupted
    while the socket closes has already taken the copy away."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    running = serving_on(0, repo, SANDBOX, None)
    assert len(folders_in(tmp_path)) == 1
    socket_closed = mock.Mock(side_effect=KeyboardInterrupt)
    monkeypatch.setattr(running, "_sock", mock.Mock(close=socket_closed))
    with pytest.raises(KeyboardInterrupt):
        running.stop()
    assert folders_in(tmp_path) == []
    monkeypatch.undo()
    running.stop()
    running.stop()
    assert folders_in(tmp_path) == []


# ---- the line ------------------------------------------------------------------------------------------------------------------------
def test_it_prints_one_line_with_the_address_and_serves_until_stopped(repo: Path, tmp_path: Path, programs: Programs) -> None:
    temp = tmp_path / "temp"
    process = programs.held(desk_started(repo, temp))
    line = line_of(process)
    assert re.match(SANDBOX_LINE, line), line
    meta = meta_of(line)
    assert (meta["app"], meta["mode"], meta["day"]) == ("desk-dashboard", "sandbox", "practice")
    assert len(folders_in(temp)) == 1                   # the sandbox's own folder, and only that
    assert stop(process) == ("", "")                    # one line, nothing more


def test_real_mode_says_so_and_makes_no_copy(own_repo: Path, tmp_path: Path, programs: Programs) -> None:
    before = tree(own_repo)
    process = programs.held(desk_started(own_repo, tmp_path / "temp", "--real"))
    line = line_of(process)
    assert re.match(REAL_LINE, line), line
    meta = meta_of(line)
    assert (meta["mode"], meta["sandbox"]) == ("real", None)
    assert folders_in(tmp_path / "temp") == []
    stop(process)
    assert tree(own_repo) == before                     # reading the morning wrote nothing


def test_without_a_root_it_serves_the_folder_it_is_started_in(repo: Path, tmp_path: Path, programs: Programs) -> None:
    process = programs.held(desk_started(None, tmp_path / "temp", cwd=repo))
    line = line_of(process)
    assert re.match(SANDBOX_LINE, line), line
    assert meta_of(line)["day"] == "practice"
    stop(process)


def test_the_sandbox_never_touches_the_repo_it_was_started_from(own_repo: Path, tmp_path: Path, programs: Programs) -> None:
    before = tree(own_repo)
    process = programs.held(desk_started(own_repo, tmp_path / "temp"))
    line_of(process)
    stop(process)
    assert tree(own_repo) == before


# ---- the day it opens on -------------------------------------------------------------------------------------------------------------
def test_the_day_is_the_option_else_the_config_file_else_practice(own_repo: Path, tmp_path: Path, programs: Programs) -> None:
    config = own_repo / "config" / "dashboard.json"
    assert opened_on(programs, own_repo, tmp_path / "a") == "practice"
    config.write_text(json.dumps({"day": "sample_day"}), encoding="utf-8")
    assert opened_on(programs, own_repo, tmp_path / "b") == "sample_day"
    assert opened_on(programs, own_repo, tmp_path / "c", "--day", "best_case") == "best_case"
    config.write_text("{}", encoding="utf-8")
    assert opened_on(programs, own_repo, tmp_path / "d") == "practice"


def test_the_example_file_is_a_config_file_that_opens_the_morning_the_workshop_teaches(own_repo: Path, tmp_path: Path,
                                                                                         programs: Programs) -> None:
    example = REPO_ROOT / "config" / "dashboard.example.json"
    document = json.loads(example.read_text(encoding="utf-8"))
    assert document["day"] == "practice"
    assert "config/dashboard.json" in document["_about"]
    shutil.copy(example, own_repo / "config" / "dashboard.json")
    assert opened_on(programs, own_repo, tmp_path / "temp") == "practice"


@pytest.mark.parametrize("day", ["../x", "a/b", "x y", ""])
def test_a_day_that_is_not_a_name_is_refused(repo: Path, tmp_path: Path, day: str) -> None:
    code, out, err = finished(desk_started(repo, tmp_path / "temp", "--day", day))
    assert (code, out) == (2, "")
    assert "A day name has only letters, digits and underscores." in err


def test_a_day_that_is_not_there_says_which_days_there_are(repo: Path, tmp_path: Path) -> None:
    code, out, err = finished(desk_started(repo, tmp_path / "temp", "--day", "nowhere"))
    assert (code, out) == (2, "")
    assert "There is no day called nowhere under inputs/" in err
    assert "practice" in err
    assert folders_in(tmp_path / "temp") == []


def test_a_config_day_that_is_not_there_says_the_file_said_it(own_repo: Path, tmp_path: Path) -> None:
    (own_repo / "config" / "dashboard.json").write_text(json.dumps({"day": "live"}), encoding="utf-8")
    code, out, err = finished(desk_started(own_repo, tmp_path / "temp"))
    assert (code, out) == (2, "")
    assert "config/dashboard.json" in err
    assert "There is no day called live under inputs/" in err


@pytest.mark.parametrize("text", ["not json {", "[1, 2]", '{"day": 7}', '{"day": ""}', '{"day": "../x"}', '"practice"'])
def test_a_config_file_that_cannot_be_used_is_refused_and_nothing_starts(own_repo: Path, tmp_path: Path, text: str) -> None:
    (own_repo / "config" / "dashboard.json").write_text(text, encoding="utf-8")
    code, out, err = finished(desk_started(own_repo, tmp_path / "temp"))
    assert (code, out) == (2, "")
    assert "config/dashboard.json" in err
    assert "Nothing was started." in err
    assert "Traceback" not in err
    assert folders_in(tmp_path / "temp") == []


# ---- the folder ----------------------------------------------------------------------------------------------------------------------
def test_a_folder_that_does_not_exist_is_refused(tmp_path: Path) -> None:
    code, out, err = finished(desk_started(tmp_path / "nowhere", tmp_path / "temp"))
    assert (code, out) == (2, "")
    assert "does not exist" in err


# ---- the helpers of these tests ------------------------------------------------------------------------------------------------------
SAYS_THEN_WAITS = ("import sys, threading; sys.stderr.write('oops\\n'); sys.stderr.flush(); print('ready', flush=True); "
                   "sys.stdout.write('half'); sys.stdout.flush(); threading.Event().wait()")
WAITS = "import threading; print('ready', flush=True); threading.Event().wait()"
IGNORES_CTRL_C = ("import signal, threading; signal.signal(signal.SIGINT, signal.SIG_IGN); print('ready', flush=True); "
                  "threading.Event().wait()")


def a_program(programs: Programs, code: str, tmp_path: Path) -> subprocess.Popen[str]:
    return programs.held(spawned([sys.executable, "-c", code], tmp_path, environment(tmp_path / "temp")))


def test_a_program_that_prints_no_line_is_killed_at_the_deadline_and_the_failure_says_what_it_did_print(tmp_path: Path,
                                                                                                         programs: Programs) -> None:
    process = a_program(programs, SAYS_THEN_WAITS, tmp_path)
    assert line_of(process) == "ready"
    with mock.patch.object(launch_support, "LINE_WITHIN", 1.0), pytest.raises(pytest.fail.Exception) as failed:
        line_of(process)
    assert "no line on stdout within 1 seconds" in str(failed.value)
    assert "'half'" in str(failed.value)
    assert "'oops\\n'" in str(failed.value)
    assert process.poll() is not None, "the program was left running"


def test_a_program_that_ends_without_a_line_fails_at_once_with_what_it_printed(tmp_path: Path, programs: Programs) -> None:
    process = a_program(programs, "import sys; sys.stderr.write('no luck\\n'); sys.exit(3)", tmp_path)
    with pytest.raises(pytest.fail.Exception) as failed:
        line_of(process)
    assert "ended without printing a line on stdout" in str(failed.value)
    assert "no luck" in str(failed.value)
    assert process.returncode == 3


def test_a_line_is_read_from_stderr_when_asked_for(tmp_path: Path, programs: Programs) -> None:
    process = a_program(programs, "import sys; sys.stderr.write('a sentence\\n'); sys.stderr.flush()", tmp_path)
    assert line_of(process, "stderr") == "a sentence"
    finished(process)


Awaited = Callable[[subprocess.Popen[str]], object]


@pytest.mark.parametrize("how", [ended, finished])
def test_a_program_that_does_not_end_is_killed_at_the_deadline_however_it_was_awaited(tmp_path: Path, how: Awaited,
                                                                                     programs: Programs) -> None:
    process = a_program(programs, WAITS, tmp_path)
    assert line_of(process) == "ready"
    with mock.patch.object(launch_support, "LINE_WITHIN", 1.0), pytest.raises(pytest.fail.Exception) as failed:
        how(process)
    assert "did not end within 1 seconds" in str(failed.value)
    assert process.poll() is not None, "the program was left running"


def test_a_program_a_test_leaves_running_is_stopped_with_ctrl_c_when_the_test_ends_and_its_pipes_closed(tmp_path: Path,
                                                                                                           programs: Programs) -> None:
    ending = Programs()
    process = programs.held(a_program(ending, WAITS, tmp_path))
    assert line_of(process) == "ready"
    ending.end()
    assert process.returncode == -signal.SIGINT
    assert [pipe.closed for pipe in (process.stdout, process.stderr) if pipe is not None] == [True, True]


def test_a_program_that_does_not_stop_on_ctrl_c_is_killed_when_its_test_ends(tmp_path: Path, programs: Programs) -> None:
    ending = Programs()
    process = programs.held(a_program(ending, IGNORES_CTRL_C, tmp_path))
    assert line_of(process) == "ready"
    with mock.patch.object(launch_support, "END_WITHIN", 1.0):
        ending.end()
    assert process.returncode == -signal.SIGKILL


def test_a_start_that_names_no_port_is_a_start_on_port_0_so_that_no_test_takes_the_port_a_person_uses(tmp_path: Path) -> None:
    with mock.patch.object(launch_support, "spawned") as spawn:
        for more in ((), ("--day", "best_case"), ("--port", "8801")):
            desk_started(tmp_path, tmp_path / "temp", *more)
    asked = [call.args[0] for call in spawn.call_args_list]
    assert [words[words.index("--port") + 1] for words in asked] == ["0", "0", "8801"]
    assert all(words.count("--port") == 1 for words in asked)
