"""What a process the App started prints, as desk/sources/output.py keeps it: numbered whole lines, each with when its end was heard, the
last 64 KB of them (at most KEEP_LINES), so the live log asks for the lines after the last one it gave and is told how many it missed.
A line waits for its end, or shows when the process lets go of its output. The text GET /processes/{id} gives is the same bytes the
process printed, and `truncated` says when more was printed than kept."""
from __future__ import annotations

import io
import os
import re
import threading

from server_support import wait_for

from desk.sources.output import KEEP_LINES, Output

UTC = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")


def filled(data: bytes, keep: int = 64 * 1024, keep_lines: int = KEEP_LINES) -> Output:
    """An Output that read `data` to its end, as the thread that reads a process's pipe does."""
    output = Output(keep, keep_lines)
    output.fill(io.BytesIO(data))
    return output


def test_each_whole_line_is_numbered_from_one_in_the_order_printed_with_when_it_was_heard() -> None:
    since = filled(b"first\nsecond\n").since(0)
    assert [(line.n, line.text) for line in since.lines] == [(1, "first"), (2, "second")]
    assert all(UTC.fullmatch(line.at) for line in since.lines)
    assert since.lines[0].heard <= since.lines[1].heard
    assert (since.printed, since.let_go, since.reading) == (2, 0, False)


def test_a_line_waits_for_its_end_and_shows_once_the_process_lets_go_of_its_output() -> None:
    output, (read_end, write_end) = Output(), os.pipe()
    reading = threading.Thread(target=output.fill, args=(os.fdopen(read_end, "rb"),), daemon=True)      # buffered, as Popen gives it
    reading.start()
    os.write(write_end, b"whole\nhalf a li")
    assert wait_for(lambda: output.so_far() == ("whole\nhalf a li", False))
    assert ([line.text for line in output.since(0).lines], output.since(0).reading) == (["whole"], True)
    os.write(write_end, b"ne")
    os.close(write_end)
    reading.join(5)
    assert ([line.text for line in output.since(0).lines], output.since(0).reading) == (["whole", "half a line"], False)
    assert output.so_far() == ("whole\nhalf a line", False)


def test_the_lines_after_a_number_are_given_and_none_before_it() -> None:
    output = filled(b"1\n2\n3\n")
    assert [line.text for line in output.since(2).lines] == ["3"]
    assert (output.since(3).lines, output.since(3).let_go) == ((), 0)


def test_lines_let_go_after_the_number_asked_for_are_counted_as_missed() -> None:
    output = filled(b"".join(b"%d\n" % n for n in range(1, 11)), keep_lines=4)
    assert [line.n for line in output.since(0).lines] == [7, 8, 9, 10]
    assert (output.since(0).let_go, output.since(3).let_go, output.since(6).let_go, output.since(8).let_go) == (6, 3, 0, 0)
    assert output.so_far() == ("7\n8\n9\n10\n", True)


def test_the_bytes_kept_are_bounded_by_whole_lines_and_a_longer_line_keeps_its_end() -> None:
    output = filled(b"aaaa\nbbbb\ncccc\n", keep=12)
    assert (output.so_far(), output.since(0).let_go) == (("bbbb\ncccc\n", True), 1)
    one_long = filled(b"x" * 70000, keep=64 * 1024)
    assert one_long.so_far() == ("x" * 64 * 1024, True)
    assert [len(line.text) for line in one_long.since(0).lines] == [64 * 1024]


def test_the_text_is_what_was_printed_and_a_cut_character_is_not_half_shown() -> None:
    assert filled(b"no end").so_far() == ("no end", False)
    assert filled(b"crlf\r\nnext\n").so_far() == ("crlf\r\nnext\n", False)
    cut = filled("é".encode() * 10, keep=5)        # the cut falls inside a character: the text begins at the next whole one
    assert cut.so_far() == ("éé", True)


def test_a_line_of_the_apps_own_request_is_numbered_as_it_is_kept() -> None:
    output = Output()
    assert (output.add("one"), output.add("two")) == (1, 2)
    assert [line.text for line in output.since(1).lines] == ["two"]


def test_a_blank_line_stays_in_the_text_but_has_no_number_so_no_reader_is_given_it_or_told_it_missed_it() -> None:
    output = filled(b"one\n\n  \t\r\ntwo\n\n")
    assert ([(line.n, line.text) for line in output.since(0).lines], output.since(0).printed) == ([(1, "one"), (2, "two")], 2)
    assert output.so_far() == ("one\n\n  \t\r\ntwo\n\n", False)
    bounded = filled(b"a\n\n\nb\n\nc\nd\n", keep_lines=3)          # keeps "", "c" and "d": "a" and "b" were let go, and two blanks
    assert [(line.n, line.text) for line in bounded.since(0).lines] == [(3, "c"), (4, "d")]
    assert (bounded.since(0).let_go, bounded.since(1).let_go, bounded.since(2).let_go) == (2, 1, 0)
    own = Output()
    assert (own.add("one"), own.add(" "), own.add("two")) == (1, None, 2)
