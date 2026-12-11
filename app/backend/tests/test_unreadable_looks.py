"""What the App says of a path it cannot look at, call by call: the seam's looks at a file or a folder (a path that is not there is not
there, and one that cannot be looked at is Unreadable and says which), the sentence for a file the disk will not give, the net on every
question of the seam, the desk log's size, the copy of a repo that cannot be made and a start that cannot be made.

These are the seam's own calls, below every endpoint: an answer cannot hold them one by one (a missing file and a file that cannot be
read both reach a page as a sentence, a name the answer's scrubber would hide), so the calls are imported from desk/sources, where they
live. A start goes through the App's context. Each is made with a file or a folder at a mode that stops an ordinary user, in a folder of
the test's own."""
from __future__ import annotations

import inspect
from collections.abc import Callable
from pathlib import Path

import pytest
from desk_support import PORT, folders_made, locked

from desk.core.context import DeskContext, open_context
from desk.settings import SANDBOX, Settings
from desk.sources.desk_log import DeskLog
from desk.sources.files import is_a_file, is_a_folder, is_there, kind_of, look_into
from desk.sources.sandbox import Sandbox, SandboxError, copy_file
from desk.sources.start import StartRefusedError
from desk.sources.unreadable import UnreadableError, disk_said_no, unreadable_on_disk_error

SEAM_PARTS = ("days", "run", "config", "logs", "harness", "agents", "spend", "notes", "memory", "marks", "feedback", "stamp")
SOMEONES_FILE = "/home/someone/repo/config/flags.json"


@pytest.fixture
def inside(tmp_path: Path) -> Path:
    """A folder of the test's own, with a file and a folder in it, that a test may lock."""
    folder = tmp_path / "inside"
    (folder / "folder").mkdir(parents=True)
    (folder / "file.json").write_text("{}", encoding="utf-8")
    return folder


# ---- what the looks say of a path ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("below", [("nothing",), ("inside", "file.json", "below")], ids=["nothing-there", "a-file-for-a-parent"])
def test_a_path_that_is_not_there_is_not_there(inside: Path, below: tuple[str, ...]) -> None:
    path = inside.parent.joinpath(*below)
    assert (kind_of(path, True), is_there(path), is_a_file(path), is_a_folder(path)) == (0, False, False, False)


def test_a_file_a_folder_and_a_link_that_leads_nowhere(inside: Path) -> None:
    (inside / "dangling").symlink_to(inside.parent / "nowhere")
    names = ("file.json", "folder", "dangling")
    assert [is_there(inside / name) for name in names] == [True, True, True]
    assert [is_a_file(inside / name) for name in names] == [True, False, False]
    assert [is_a_folder(inside / name) for name in names] == [False, True, False]


@pytest.mark.parametrize("look", [is_there, is_a_file, is_a_folder])
def test_a_path_in_a_folder_that_cannot_be_searched_is_unreadable_and_named_and_never_not_there(inside: Path,
                                                                                                look: Callable[[Path], bool]) -> None:
    with locked(inside), pytest.raises(UnreadableError) as caught:
        look(inside / "file.json")
    assert "file.json cannot be looked at" in str(caught.value)
    assert str(inside.parent) not in str(caught.value)


def test_a_folder_that_cannot_be_listed_is_unreadable_and_named(inside: Path) -> None:
    with locked(inside, 0o300), pytest.raises(UnreadableError) as caught:      # it may be searched and not listed
        look_into(inside)
    assert str(caught.value) == "inside cannot be read (permission denied)."


def test_a_folder_that_can_be_listed_and_a_path_that_is_not_a_folder_are_let_through(inside: Path) -> None:
    assert [look_into(inside), look_into(inside / "file.json"), look_into(inside / "nothing")] == [None, None, None]


# ---- what the disk said --------------------------------------------------------------------------------------------------------------
def test_the_sentence_names_the_file_and_never_its_place() -> None:
    problem = PermissionError(13, "Permission denied", "/home/someone/repo/config/people.json")
    assert disk_said_no(problem) == "people.json cannot be read (permission denied)."


def test_the_sentence_when_the_disk_names_no_file() -> None:
    assert disk_said_no(OSError()) == "A file cannot be read (the disk said no)."


# ---- the net of every part of the seam -----------------------------------------------------------------------------------------------
class Part:
    """A part of the seam, with what its net must do."""

    def asks(self) -> None:
        raise PermissionError(13, "Permission denied", SOMEONES_FILE)

    def _private(self) -> None:
        raise PermissionError(13, "Permission denied", SOMEONES_FILE)

    def is_not_a_disk_problem(self) -> None:
        raise KeyError("not the disk")

    def answers(self) -> int:
        return 7


def test_a_part_with_the_net_says_the_file_and_leaves_the_rest_alone() -> None:
    part = unreadable_on_disk_error(Part)()
    with pytest.raises(UnreadableError) as caught:
        part.asks()
    assert str(caught.value) == "flags.json cannot be read (permission denied)."
    assert part.answers() == 7
    with pytest.raises(PermissionError):
        part._private()                    # a part's own helper is not a question: it is left as it is
    with pytest.raises(KeyError):
        part.is_not_a_disk_problem()


def test_every_part_of_the_seam_has_the_net_on_every_question_it_answers(context: DeskContext) -> None:
    parts = [getattr(context.source, name) for name in SEAM_PARTS]
    asked = [(type(part).__name__, name, method) for part in parts for name, method in inspect.getmembers(type(part), inspect.isfunction)
             if not name.startswith("_")]
    assert len(asked) > 50
    assert [f"{part}.{name}" for part, name, method in asked if not hasattr(method, "__wrapped__")] == [], "an OSError would be a 500"


# ---- what the desk log says of its size ----------------------------------------------------------------------------------------------
def as_written(text: str) -> str:
    """The desk log's scrubber, for a log of a test's own folder: nothing of this machine to take out."""
    return text


def test_no_desk_log_yet_is_no_bytes(inside: Path) -> None:
    assert DeskLog(inside, as_written).size() == 0


def test_a_desk_log_that_cannot_be_looked_at_is_an_error_and_never_no_bytes(inside: Path) -> None:
    with locked(inside), pytest.raises(PermissionError):
        DeskLog(inside, as_written).size()


def test_a_full_desk_log_is_full_by_the_size_already_read_and_by_the_size_on_disk(inside: Path) -> None:
    log = DeskLog(inside, as_written, limit_bytes=10)
    log.path.write_text("x" * 10, encoding="utf-8")
    assert (log.is_full(), log.is_full(9), log.is_full(10)) == (True, False, True)


# ---- what the copy of a repo says ----------------------------------------------------------------------------------------------------
def test_a_file_that_cannot_be_written_to_is_named_by_its_place_in_the_repo(inside: Path) -> None:
    with locked(inside, 0o500), pytest.raises(SandboxError) as caught:          # it may be listed and nothing may be put in it
        copy_file(str(inside / "file.json"), str(inside / "copy.json"), "config/file.json")
    assert str(caught.value) == "config/file.json cannot be copied (permission denied), so no copy was made."


def test_a_repo_that_cannot_be_searched_is_named_by_the_first_place_the_copy_needs_and_leaves_no_folder(inside: Path) -> None:
    made, watching = folders_made()
    with watching, locked(inside, 0o400), pytest.raises(SandboxError) as caught:
        Sandbox(inside)
    assert str(caught.value) == "premarket cannot be copied (permission denied), so no copy was made."
    assert made
    assert [folder for folder in made if Path(folder).exists()] == []


# ---- what starting says of a folder it cannot list -----------------------------------------------------------------------------------
def starting(root: Path) -> Settings:
    return Settings(root=root, mode=SANDBOX, port=PORT)


def test_the_days_that_cannot_be_listed_stop_the_start_with_one_sentence(inside: Path) -> None:
    (inside / "inputs").mkdir()
    made, watching = folders_made()
    with watching, locked(inside / "inputs", 0o300), pytest.raises(StartRefusedError) as caught:
        open_context(starting(inside))
    assert str(caught.value) == ("inputs cannot be read (permission denied). The dashboard does not know which days there are. "
                                 "Nothing was started.")
    assert made == []                      # and nothing was: the sandbox's copy was not begun


def test_a_config_that_cannot_be_looked_at_stops_the_start_too(inside: Path) -> None:
    (inside / "config").mkdir()
    (inside / "inputs").mkdir()
    with locked(inside / "config"), pytest.raises(StartRefusedError) as caught:
        open_context(starting(inside))
    assert "config/dashboard.json cannot be looked at" in str(caught.value)
    assert str(caught.value).endswith("Nothing was started.")
