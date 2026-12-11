"""The cursor of GET /api/live: given back as `after`, it gets only the lines that came since, and `missed` counts the lines after it that
the answer does not give (let go by a process's bounded output, or older than the 500 an answer holds). A cursor that does not parse, that
is not one the server gave for the day, or that names a place the server no longer holds is 400 `bad_cursor`. A log that cannot be read
leaves its lines out with its sentence in `problems`, and the other sources are still read."""
from __future__ import annotations

from collections.abc import Iterator

import pytest
from deciding_support import ANALYST
from desk_support import PRACTICE, done, refused
from live_support import LIVE, called, live, told
from processes_support import Desk, desk_of
from stand_in import StandIn, a_line

from desk.settings import Settings
from desk.sources.output import Output
from desk.sources.registry import Opened, Registry

TWELVE = f"{a_line('say')} 12 0"
OTHER_DAY = "best_case"
GUARD_LOG = "runs/.activity.jsonl"


@pytest.fixture
def desk(settings: Settings) -> Iterator[Desk]:
    """The App in sandbox mode, its stand-in guard allowing one line of the Terminal."""
    with desk_of(settings, StandIn(guard_allows=(TWELVE,))) as opened:
        yield opened


def a_line_held(desk: Desk, output: Output | None = None, day: str = PRACTICE) -> str:
    """A line of the Terminal the App holds as running, as the services hold one: its id."""
    return desk.app.registry.hold(Opened("terminal", day, ANALYST, "a line"), output)


def printed(desk: Desk, process: str, *texts: str) -> None:
    """Lines a command of the App's own request printed, as the services keep them."""
    for text in texts:
        desk.app.registry.printed(process, text)


def test_a_cursor_given_back_gets_only_what_came_since_and_nothing_when_nothing_came(desk: Desk) -> None:
    process = a_line_held(desk)
    printed(desk, process, "one")
    first = live(desk)
    assert [line["text"] for line in first["lines"] if line["source"] == "output"] == ["one"]
    assert live(desk, first["cursor"])["lines"] == []
    printed(desk, process, "two")
    called(desk.root, "Read", {"file_path": "inputs/practice/borrow_check.csv"}, "s1")
    desk.app.registry.answered(process)
    since = live(desk, first["cursor"])
    assert [(line["source"], line["text"]) for line in since["lines"]][:1] == [("output", "two")]
    assert {line["source"] for line in since["lines"]} == {"output", "process", "guard"}
    assert (since["missed"], live(desk, since["cursor"])["lines"]) == (0, [])


def test_a_new_process_since_the_cursor_is_given_whole(desk: Desk) -> None:
    cursor = live(desk)["cursor"]
    answer = done(desk.post("/api/terminal", {"day": PRACTICE, "line": TWELVE, "by": ANALYST}))     # its line as the answers say it
    since = live(desk, cursor)
    assert [line["source"] for line in since["lines"] if line["process"] == answer["process"]] == ["process", "output", "process"]
    assert told(since, "desk")[0] == ("desk", ANALYST, f"typed in the Terminal: {answer['line']}", "info")


def test_lines_a_process_let_go_after_the_cursor_are_missed_and_counted(desk: Desk) -> None:
    process = a_line_held(desk, Output(keep_lines=4))
    printed(desk, process, "1", "2")
    cursor = live(desk)["cursor"]
    printed(desk, process, *[str(n) for n in range(3, 11)])
    since = live(desk, cursor)
    assert ([line["text"] for line in since["lines"]], since["missed"]) == (["7", "8", "9", "10"], 4)


def test_one_answer_holds_at_most_500_lines_after_a_cursor_and_200_without_the_newest_of_them(desk: Desk) -> None:
    process = a_line_held(desk)
    cursor = live(desk)["cursor"]
    printed(desk, process, *[str(n) for n in range(1, 601)])
    since = live(desk, cursor)
    assert ([line["text"] for line in since["lines"]], since["missed"]) == ([str(n) for n in range(101, 601)], 100)
    latest = live(desk)
    assert ([line["text"] for line in latest["lines"]], latest["missed"]) == ([str(n) for n in range(401, 601)], 0)


def test_a_cursor_that_does_not_parse_is_refused(desk: Desk) -> None:
    for after in ("", "x", "c0.0", "c00.0.0", "c-1.0.0", "c0.0.0_", "c0.0.0_1.0", "c0.0.0 ", "c" + "1" * 30 + ".0.0",
                  "c0.0.0" + "_1.0.0" * 200, "c0000000g.practice.0.0.0", "c00000000.prac-tice.0.0.0", "c0000000.practice.0.0.0"):
        message = refused(desk.client.get(LIVE, params={"day": PRACTICE, "after": after}), 400, "bad_cursor")
        assert message.endswith("Read the log again with no `after`.")


def test_a_cursor_that_names_what_the_server_does_not_hold_is_refused(desk: Desk) -> None:
    process = a_line_held(desk)
    printed(desk, process, "one")
    cursor = live(desk)["cursor"]
    head, held = cursor.split("_")
    launch, day, number, guard, desk_log = head.removeprefix("c").split(".")
    start = f"c{launch}.{day}"
    for after in (f"{head}_{process.removeprefix('p')}.2.1",                  # more lines than it printed
                  f"{head}_{process.removeprefix('p')}.1.9",                  # more moments than it had
                  f"{start}.{int(number) + 1}.{guard}.{desk_log}_{held}",     # a process the App never started
                  head,                                                        # a process at work that it leaves out
                  f"{start}.{number}.1.{desk_log}_{held}",                     # inside a line of the guard's log, or past its end
                  f"{start}.{number}.{guard}.1_{held}"):                       # the same in the desk log
        refused(desk.client.get(LIVE, params={"day": PRACTICE, "after": after}), 400, "bad_cursor")
    refused(desk.client.get(LIVE, params={"day": OTHER_DAY, "after": cursor}), 400, "bad_cursor")


def test_a_cursor_of_another_day_or_of_an_earlier_launch_of_the_app_is_refused(desk: Desk) -> None:
    cursor = live(desk)["cursor"]                       # nothing at work: the cursor names no process
    refused(desk.client.get(LIVE, params={"day": OTHER_DAY, "after": cursor}), 400, "bad_cursor")
    desk.app.registry = Registry()                      # the App launched again: its processes are numbered from p1 again
    printed(desk, a_line_held(desk), "of the new launch")
    refused(desk.client.get(LIVE, params={"day": PRACTICE, "after": cursor}), 400, "bad_cursor")
    assert [line["text"] for line in live(desk)["lines"] if line["source"] == "output"] == ["of the new launch"]


def test_a_step_line_read_before_its_step_is_marked_done_is_given_once_as_its_step(desk: Desk) -> None:
    process = desk.app.registry.hold(Opened("checks", PRACTICE, ANALYST, steps=("load", "validate")))
    cursor = live(desk)["cursor"]
    number = desk.app.registry.printed(process, "1 load  22 files read")        # the checks keep the step's line first,
    between = live(desk, cursor)                                                 # a read comes now,
    desk.app.registry.step_done(process, 1, "22 files read", line=number)       # then they mark its step done with it
    after = live(desk, between["cursor"])
    texts = [line["text"] for line in between["lines"] + after["lines"]]
    assert "1 load 22 files read" not in texts                                   # as the log clips it: one space
    assert texts.count("Step 1 of 2, load: 22 files read") == 1
    desk.app.registry.printed(process, "2 rows  are not a step's line")         # a line like one that no step takes is given
    desk.app.registry.answered(process)
    assert "2 rows are not a step's line" in [line["text"] for line in live(desk, after["cursor"])["lines"]]


def test_a_cursor_older_than_a_process_the_app_let_go_is_refused(desk: Desk) -> None:
    cursor = live(desk)["cursor"]
    for _ in range(51):
        desk.app.registry.answered(a_line_held(desk, day=OTHER_DAY))
    refused(desk.client.get(LIVE, params={"day": PRACTICE, "after": cursor}), 400, "bad_cursor")


def test_a_log_that_cannot_be_read_says_so_and_the_other_sources_are_still_read(desk: Desk) -> None:
    (desk.root / GUARD_LOG).mkdir(parents=True)
    process = a_line_held(desk)
    answer = live(desk)
    assert [problem["part"] for problem in answer["problems"]] == ["guard"]
    assert [line["process"] for line in answer["lines"]] == [process]


def test_a_damaged_line_of_the_guards_log_is_left_out_and_counted(desk: Desk) -> None:
    called(desk.root, "Read", {"file_path": "inputs/practice/borrow_check.csv"}, "s1")
    with (desk.root / GUARD_LOG).open("a", encoding="utf-8") as log:
        log.write("not json\n")
    answer = live(desk)
    assert answer["problems"] == [{"part": "guard", "sentence": "1 line of the guard's log (.activity.jsonl) could not be read as a "
                                                               "record, so it is left out."}]
