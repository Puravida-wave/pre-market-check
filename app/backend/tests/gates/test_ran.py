"""tests/ran.py, proved both ways with pytest's own `pytester`: a session in which every test ran passes, and each way a test can be
left unrun fails the session with its own sentence under "every test ran". Each case runs pytest on a module of its own, in a folder of its
own, with the plugin loaded as the gate loads it (`-p ran`)."""
from __future__ import annotations

import pytest

EVERY = "--every-test-runs"
SECTION = "every test ran"
NO_TEST_RAN = "No test ran."


def run(pytester: pytest.Pytester, source: str, *args: str) -> pytest.RunResult:
    """pytest over one module, test_it.py, holding `source`, with the plugin loaded."""
    pytester.makepyfile(test_it=source)
    return pytester.runpytest("-p", "ran", "-p", "no:cacheprovider", *args)


def said(result: pytest.RunResult) -> list[str]:
    """The lines under "every test ran", in order. [] when the session printed none."""
    lines = result.outlines
    at = next((n for n, line in enumerate(lines) if f" {SECTION} " in line), None)
    if at is None:
        return []
    return [line for line in lines[at + 1:] if line and not line.startswith("=")]


# ---- a session in which every test ran --------------------------------------------------------------------------------------------------
def test_a_session_in_which_every_declared_test_ran_passes_and_says_nothing(pytester: pytest.Pytester) -> None:
    result = run(pytester, """
import pytest

def test_one():
    assert 1 == 1

@pytest.mark.parametrize("n", [1, 2])
def test_each(n):
    assert n

class TestThem:
    def test_inside(self):
        assert True
""", EVERY)
    assert result.ret == pytest.ExitCode.OK
    result.assert_outcomes(passed=4)
    assert said(result) == []


def test_a_test_that_fails_still_fails_and_is_not_said_to_have_been_left_unrun(pytester: pytest.Pytester) -> None:
    result = run(pytester, "def test_one():\n    assert 1 == 2\n", EVERY)
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    result.assert_outcomes(failed=1)
    assert said(result) == []


# ---- a mark that leaves a test unrun is refused at collection --------------------------------------------------------------------------
def test_a_skip_mark_fails_the_session(pytester: pytest.Pytester) -> None:
    result = run(pytester, "import pytest\n\n@pytest.mark.skip(reason='later')\ndef test_one():\n    assert True\n")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert said(result) == ["test_it.py::test_one is marked skip: a test of the App always runs.",
                            "test_it.py::test_one was skipped: later.", NO_TEST_RAN]


def test_a_skipif_mark_is_refused_even_when_its_condition_is_false_and_the_test_ran(pytester: pytest.Pytester) -> None:
    result = run(pytester, "import pytest\n\n@pytest.mark.skipif(False, reason='never')\ndef test_one():\n    assert True\n")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    result.assert_outcomes(passed=1)
    assert said(result) == ["test_it.py::test_one is marked skipif: a test of the App always runs."]


def test_an_xfail_mark_on_a_test_that_fails_is_refused_and_so_is_the_xfail(pytester: pytest.Pytester) -> None:
    result = run(pytester, "import pytest\n\n@pytest.mark.xfail(reason='known')\ndef test_one():\n    assert False\n")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert said(result) == ["test_it.py::test_one is marked xfail: a test of the App always runs.",
                            "test_it.py::test_one xfailed: a test of the App passes or fails, and is never expected to fail.", NO_TEST_RAN]


def test_an_xfail_mark_on_a_test_that_passes_is_refused_and_so_is_the_xpass(pytester: pytest.Pytester) -> None:
    result = run(pytester, "import pytest\n\n@pytest.mark.xfail(reason='known')\ndef test_one():\n    assert True\n")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert said(result) == ["test_it.py::test_one is marked xfail: a test of the App always runs.",
                            "test_it.py::test_one xpassed: a test of the App passes or fails, and is never expected to fail."]


def test_an_empty_parametrize_list_is_a_skip_mark_and_is_refused(pytester: pytest.Pytester) -> None:
    result = run(pytester, "import pytest\n\n@pytest.mark.parametrize('n', [])\ndef test_each(n):\n    assert n\n\ndef test_one():\n"
                           "    assert True\n")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert said(result) == ["test_it.py::test_each[NOTSET] is marked skip: a test of the App always runs.",
                            "test_it.py::test_each[NOTSET] was skipped: got empty parameter set for (n)."]


def test_a_mark_on_the_whole_module_is_refused_on_each_of_its_tests(pytester: pytest.Pytester) -> None:
    result = run(pytester, "import pytest\n\npytestmark = pytest.mark.skipif(False, reason='never')\n\ndef test_one():\n"
                           "    assert True\n\ndef test_two():\n    assert True\n")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert said(result) == ["test_it.py::test_one is marked skipif: a test of the App always runs.",
                            "test_it.py::test_two is marked skipif: a test of the App always runs."]


# ---- a skip while the session runs ------------------------------------------------------------------------------------------------------
def test_a_test_that_skips_itself_fails_the_session(pytester: pytest.Pytester) -> None:
    result = run(pytester, "import pytest\n\ndef test_one():\n    pytest.skip('no network')\n\ndef test_two():\n    assert True\n")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    result.assert_outcomes(passed=1, skipped=1)
    assert said(result) == ["test_it.py::test_one was skipped: no network."]


def test_a_fixture_that_skips_fails_the_session(pytester: pytest.Pytester) -> None:
    result = run(pytester, "import pytest\n\n@pytest.fixture\ndef server():\n    pytest.skip('no port free')\n\n"
                           "def test_one(server):\n    assert True\n\ndef test_two():\n    assert True\n")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert said(result) == ["test_it.py::test_one was skipped: no port free."]


def test_a_test_that_xfails_while_it_runs_fails_the_session(pytester: pytest.Pytester) -> None:
    result = run(pytester, "import pytest\n\ndef test_one():\n    pytest.xfail('not yet')\n\ndef test_two():\n    assert True\n")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert said(result) == ["test_it.py::test_one xfailed: a test of the App passes or fails, and is never expected to fail."]


def test_a_module_skipped_while_it_is_collected_fails_the_session(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(test_other="def test_two():\n    assert True\n")
    result = run(pytester, "import pytest\n\npytest.importorskip('no_such_module_anywhere')\n\ndef test_one():\n    assert True\n")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert said(result) == ["test_it.py was skipped while it was collected: could not import 'no_such_module_anywhere': "
                            "No module named 'no_such_module_anywhere'."]


def test_a_session_in_which_no_test_ran_fails(pytester: pytest.Pytester) -> None:
    result = run(pytester, "VALUE = 1\n")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert said(result) == [NO_TEST_RAN]


# ---- with --every-test-runs, every test a module declares ran -------------------------------------------------------------------------
LEFT_OUT = "test_it.py::{} is declared, and was not collected or was left out of this run: it never ran."


def test_a_test_left_out_with_k_fails_only_with_the_option(pytester: pytest.Pytester) -> None:
    source = "def test_one():\n    assert True\n\ndef test_two():\n    assert True\n"
    plain = run(pytester, source, "-k", "one")
    assert plain.ret == pytest.ExitCode.OK
    assert said(plain) == []
    every = pytester.runpytest("-p", "ran", "-p", "no:cacheprovider", EVERY, "-k", "one")
    assert every.ret == pytest.ExitCode.TESTS_FAILED
    assert said(every) == [LEFT_OUT.format("test_two")]


def test_a_test_left_out_with_deselect_fails_with_the_option(pytester: pytest.Pytester) -> None:
    result = run(pytester, "def test_one():\n    assert True\n\ndef test_two():\n    assert True\n", EVERY,
                 "--deselect", "test_it.py::test_two")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert said(result) == [LEFT_OUT.format("test_two")]


def test_a_test_in_a_class_pytest_cannot_collect_fails_with_the_option(pytester: pytest.Pytester) -> None:
    result = run(pytester, "class TestThem:\n    def __init__(self):\n        self.n = 1\n\n    def test_inside(self):\n"
                           "        assert self.n\n\ndef test_one():\n    assert True\n",
                 EVERY, "-W", "ignore::pytest.PytestCollectionWarning")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert said(result) == [LEFT_OUT.format("TestThem::test_inside")]


def test_a_test_declared_twice_under_one_name_fails_with_the_option(pytester: pytest.Pytester) -> None:
    result = run(pytester, "def test_one():\n    assert False\n\ndef test_one():\n    assert True\n", EVERY)
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    result.assert_outcomes(passed=1)
    assert said(result) == ["test_it.py::test_one is declared 2 times under one name: only the last of them runs."]


def test_a_module_the_session_was_not_asked_to_run_is_not_held(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(test_other="def test_two():\n    assert True\n")
    result = run(pytester, "def test_one():\n    assert True\n", EVERY, "test_it.py")
    assert result.ret == pytest.ExitCode.OK
    assert said(result) == []
