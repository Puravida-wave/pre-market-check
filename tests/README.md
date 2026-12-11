# Tests

The tests of the engine (`premarket/`) and of Practice's server. The tests of the desk App have their own folders, listed at the end.

## Run them

```
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests          every test of this folder (takes some minutes: several start a server)
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests/unit/days -t tests       one folder
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p "test_sample_check.py" -v       one file
```

`PYTHONDONTWRITEBYTECODE=1` keeps Python from writing `__pycache__` folders: a few tests look that the repo is left as it was found.
No test starts Claude Code, reads a key or spends anything: the agent is a stand-in program (`server_support.fake_claude` here, `stand_in.py` in the
App's tests, sample 6) and the judge is `fake_judge.py`.
A test never changes `inputs/`, `config/` or `runs/`: it copies what it needs into a temporary folder (`support.TempCase`).

## Where a test goes

```
tests/
  unit/<package>/test_<module>.py     one module at a time, in the folder of its package (premarket/days/ -> tests/unit/days/)
  unit/test_layers.py                 which package may import which (the table every package's __init__.py points to)
  integration/                        tests that run several packages together, or hold something about the whole repo
  samples/                            six small tests to copy, one for each kind of test (below)
  hooks/                              the tests of the Claude Code hooks in .claude/hooks/, and their payloads
  fixtures/lab_day/                   the small day most tests run on
  support.py  server_support.py  history_support.py  guard_support.py  acceptance.py  fake_judge.py  make_golden.py
                                      helpers that hold no test (what each does is in its first lines)
  test_borrow_rule.py                 chapter 3's test: the workshop's own, so it stays where the guard and the chapter text name it
```

A test file keeps the name it had when the engine was one folder (`test_day_lock.py` tests `premarket/days/lock.py`). A module that a package's
name began (`day_lock`, `agent_run`, and the `history_` of `history_rows` in `ledger/`) lost that word when it moved, and its test did not: the name is how the test is found in the
docs and in the history. To find the test of a module, look in `tests/unit/<its package>/`, then search the folder for its name.

To add a test:

1. It checks one module or one check: `tests/unit/<package>/test_<what>.py` (create the folder's `__init__.py` if the package is new).
2. It needs two or more packages together, or reads the whole repo (every file parses, nothing starts a process): `tests/integration/`.
3. It is about a hook: `tests/hooks/`.
4. It is about the App's server or page: `app/backend/tests/` or `app/frontend/src/` (below).

Every test file starts with a docstring that says what it holds, and every test name says what must be true, in words
(`test_a_red_alert_nobody_acknowledged_is_a_discrepancy_that_cites_its_line`). Helpers that hold no test go beside the tests that use them,
or in the support modules above when two folders use them.

## The six samples

Each sample is a real test that passes, annotated with the steps to copy. Copy the one that looks like what you are testing, rename it and change
what it says.

| Sample | Copy it to test | Run it |
|---|---|---|
| `tests/samples/test_sample_check.py` | a check of `premarket/checks/`, on a day of its own | `python3 -m unittest discover -s tests -p "test_sample_check.py" -v` |
| `tests/samples/test_sample_golden.py` | something the engine must keep saying: a recorded answer in `evals/golden/` | `... -p "test_sample_golden.py" -v` |
| `tests/samples/test_sample_hook.py` | what a hook decides about one call, from a payload file in `tests/samples/payloads/` | `... -p "test_sample_hook.py" -v` |
| `app/backend/tests/samples/test_sample_route.py` | one endpoint of the desk App | `cd app/backend && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:../.. python3 -m pytest -q -p no:cacheprovider tests/samples` |
| `app/frontend/src/samples/EvalsScreenSample.test.tsx` | what a person sees on a screen of the App's page | `cd app/frontend && NODE_ENV=test npx vitest run src/samples` |
| `app/backend/tests/samples/test_sample_agent_run.py` | what the App does around a run of the agents, with the App's stand-in (`app/backend/tests/stand_in.py`) | `cd app/backend && ... pytest tests/samples` (as for the route) |

The samples keep to the same rules as every other test (below), and a sample that stops passing is fixed in the same change that broke it.

## Rules every test keeps

- Say what must be true, with the numbers and the words the desk would see: a test that only checks "it did not fail" does not count.
- One fact to an assertion, so that a failure names the fact.
- A test that cannot run on this machine (it needs a time zone file, a free port, a user that is not root) skips itself and says why in the reason. CI
  lists every skip. A test is never switched off, or edited, to get a green run: a failing test is a finding.
- Wait for the thing you expect (`server_support.wait_for`), not for a time.
- A recorded answer (`evals/golden/`) is written again by its script (`python3 tests/make_golden.py`), and the diff is read before it is kept.

## The other suites

| What | Where | Run |
|---|---|---|
| The desk App's server | `app/backend/tests/` (one `test_<area>.py` per area, a folder per gate) | `cd app/backend && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:../.. python3 -m pytest -q -p no:cacheprovider` |
| The desk App's page and its rules | `app/frontend/src/` (a test beside its file, helpers in `test/` folders) | `cd app/frontend && npm test` |
| Practice's page and the shared parts | `practice-web/src/` | `cd practice-web && npm test` |
| All the App's gates, in their order | `scripts/check_dashboard.py` | `python3 scripts/check_dashboard.py` |
