# The harness of the dashboard's code

The rules of the desk App's code (`app/backend/`, the server, and `app/frontend/`, the page) are held by checks, not by memory. This page says how to run them, how to read a failure, and how to add a rule. The rules themselves, and why they are there, are in `docs/dashboard/contract.md` (The harness, One source of truth, and the limits under "What the page leaves out").

## Two things called "harness"

The word has two meanings in this repo, and this page is about the second.

- **The agent's harness** is everything around the model that keeps it inside its job: the lead's skill, the helpers' tools, the guard hook, the stop check, the deny rules, the switch, the limits of a run, the number check and the approval gate. The dashboard shows it on its Controls screen.
- **The code's harness** is the set of checks that hold the dashboard's own code to its rules: the size of a function, the layers of the server, what a screen may import, what the page leaves out. A rule that is broken fails with the file, the line and the rule's own sentence.

## Run it

```
python3 scripts/check_dashboard.py
python3 scripts/check_dashboard.py --list
python3 scripts/check_dashboard.py --only types,rules
python3 scripts/check_dashboard.py --lines 0
```

It runs the gates below in the order of `docs/dashboard/contract.md`, and stops at nothing: every gate reports, then a table says which passed. The exit code is 0 when all passed and 1 when one did not. `--only` takes the keys of the table. `--lines` is how much of a failing step to show (60 by default, 0 for all of it). `--allow-missing` lets a step that could not run (below) go without failing the run. The script installs nothing, uses no network, starts nothing on the app's ports and reads none of the folders no agent reads.

| Key | Gate | What runs | Where its rules are |
|---|---|---|---|
| `server` | The server's tests | pytest over every test of `app/backend/tests/` that no other gate owns (the folders of the other gates are left out by name, so a new file anywhere else is in this gate the day it is written) | `app/backend/tests/` |
| `attacks` | The attacks | pytest over `tests/attacks` | `app/backend/tests/attacks/` |
| `shape` | The server's shape | pytest over `tests/shape`: the rules over `app/backend/desk/` and over the App's tests, and each rule both ways | `app/backend/tests/shape/rules/` |
| `types` | The types | `npm run typecheck` in `practice-web` (Practice and the shared code), then in `app/frontend` | `app/frontend/tsconfig.json`, `practice-web/tsconfig.json` |
| `screens` | The screens' tests | vitest over `app/frontend/src`, less the rules and the recorded answers | `app/frontend/src/**/*.test.tsx` |
| `rules` | The screens' shape | vitest over `app/frontend/src/rules`, less the counted limits and the boundaries (gate `source`): the rules, the judge of an edited file, the runner's judge and every exceptions list | `app/frontend/src/rules/` |
| `simple` | What the page leaves out | vitest over `simple.test.tsx` (every screen of the route table at every recorded moment that holds a whole page), its helpers' tests and `bar.test.tsx` | `app/frontend/src/rules/simple.limits.ts` |
| `join` | The join | pytest over `tests/join` (the recorded answers in `app/contract/` are the App's, byte for byte, and its key table is the contract's), then vitest over `app/frontend/src/contract` | `app/backend/tests/join/`, `app/frontend/src/contract/` |
| `page` | The built page | pytest over `tests/page`, then a build of the page into a temporary folder compared with `app/frontend/dist` | `app/backend/tests/page/` |
| `guard` | The agent's wall | pytest over `tests/guard` | `app/backend/tests/guard/` |
| `source` | One source of truth | vitest over `practice-web/src/shared/rules`, then over `app/frontend/src/rules/boundaries` (the App's imports leave its `src` only as `@shared`, and nothing exists twice in the App and the shared parts), then the server's half, pytest over `tests/source` | `practice-web/src/shared/rules/`, `app/frontend/src/rules/boundaries.rules.ts`, `app/backend/tests/source/` |
| `principles` | The principles | pytest over `tests/principles` | `app/backend/tests/principles/` |
| `lint` | Lint | `ruff check`, with the repo's `ruff.toml` and, for `app/backend`, its own `pyproject.toml` | CI's `lint` job |

### A green count is not enough: the runner

A test file is never left out and a gate never names a place that is not there, and `app/backend/tests/gates/test_check_dashboard.py` holds both: every test file of `app/backend/tests/`, of `app/frontend/src/` and of `practice-web/src/shared/rules/` is run by exactly one gate (a file in none, or in two, is named), and every place a gate names holds a test. A gate of the server owns a folder of `app/backend/tests/` (`OWNED_FOLDERS` in the script), and the first gate runs every test outside them, so a new file needs no edit of a list. The script's own tests, in `app/backend/tests/gates/`, run in the first gate.

A count that says "passed" does not say that every test ran, so each gate asks what happened to every test, and fails when:

- a test was **skipped**, marked **todo**, or marked as an **expected failure**, whether it failed or passed;
- a place **declares a test and has no result**: a `def test_*` of a module that nothing collected, an empty `parametrize` list, and in vitest no result inside an `it(...)` call (`it.each([])`, a loop over nothing, a branch never taken);
- **nothing ran** at all.

pytest is judged in its own process by `app/backend/tests/ran.py`, a plugin every run of the App's tests loads: it refuses a skip or xfail mark as the tests are collected, fails the run on a skipped, xfailed or xpassed test, and with `--every-test-runs`, which every pytest step of the gates passes, reads each module's text for the tests it declares. `app/backend/tests/gates/test_ran.py` proves it both ways with pytest's own `pytester`. Every pytest step also has a temp folder of its own (`--basetemp`, under the run's folder), so two runs never delete each other's copies. vitest is run by `scripts/gate_runner.py` (`cd app/frontend && NODE_ENV=test python3 ../../scripts/gate_runner.py vitest ARGUMENT...`, which you can run alone), which asks vitest for its JSON report and has the judge of the page read it: `app/frontend/src/rules/ran.ts`, run by `app/frontend/scripts/judge.run.mjs --report`, reads each test file by the compiler.

A failure is named as the rules name it: `path:line  the sentence  (what was found)`. The source rules (below) read the text first and are the quick line; the runner reads what happened. Two ways a test can be no test that the runner cannot see are held by the source rules: `it.fails` reports as passed, and a test that cannot fail (`expect(page()).toBe(page())`, a sum of literals, a `return` before the check, `self.assertTrue(True)`, a check under `if False`).

CI runs this same command: its `dashboard` job has Python and Node, installs the packages of `app/frontend` and `practice-web` and `pip install -e "app/backend[dev]"` (the App's server, its test tools and ruff; this script installs nothing), and runs `python3 scripts/check_dashboard.py`. So "the same gates as CI" is true by construction, and `app/backend/tests/gates/test_ci.py` reads the workflow as jobs and steps (not as text) to keep it so: each job's commands are the expected ones, nothing is switched off with `if: false` or `continue-on-error`, no command hides a failure (`|| true`, `set +e`, or a pipe in a shell that does not stop at the first failure), and the last job waits for every other. Each way to switch a part of CI off that is known is written there as a changed copy of the workflow, and each must have a problem. One ruff holds the code: the version CI pins (`RUFF_VERSION`) is the one `app/backend[dev]` pins, and the test fails when they differ.

What CI runs that the local command does not:

- **Python 3.9 as well as 3.11**, in the `python` job, which runs every `tests/test_*.py` of the engine and Practice. The App needs Python 3.11, and its tests run in the gates.
- **The `evals` job**: the engine against the answer keys.
- **The check that the tests left the checkout clean**, after the `python` job's tests.
- **The web apps' own checks**: Practice's typecheck, tests, build and committed bundle, and the App's build and committed bundle in the checkout itself (the gate `page` builds into a temporary folder).

The one difference in the lint: the `lint` gate leaves out the five folders that no agent reads (`evals/golden`, `evals/reference`, `feedback`, `docs/example-runs`, `workshop/finished`), so that no tool of this script reads them. CI's `lint` job reads them, so a green `lint` gate can be red in CI there. That is kept on purpose, and said here.

## Read a failure

A rule names the file, the line, its own sentence and what it found:

```
screens/markets/Example.tsx:41  A component is at most 80 lines of code, a test 60 and any other function 40: split it.  (Example is 93 lines)
```

Open the file at that line and change the code until the sentence is true. The sentence is the whole rule: there is nothing else to look up.

A step that cannot run says what it lacks, in plain words, and the run does not pass:

- `app/frontend/package.json has no script typecheck` is a type check that is not in that folder's scripts.
- `app/frontend/node_modules/.bin/vitest is not there (run npm ci in app/frontend; this script installs nothing)`: run `npm ci` in that folder once, yourself.
- `python3 cannot import pytest, fastapi (pip install -e "app/backend[dev]"; this script installs nothing)`: the App's server and its test tools are not installed for the `python3` the gates run.
- `ruff is not installed (this script installs nothing)`: `app/backend[dev]` installs the version that `ruff.toml` was set for.

## No quiet exceptions

Every rule test has one list at its top, `EXCEPTIONS` in the TypeScript tests and in `app/backend/tests/shape/rules/tables.py`. An entry reads `path: the reason in three words or more, by Name on YYYY-MM-DD`: a person and a day, not a team or an agent, and a day that is a date. The list is empty. A file in it is not held to the rule. Nobody adds to it to make a check pass: a rule that is wrong is changed, with its proofs, and code that breaks a rule is fixed. When a name or a file honestly has to differ, the entry says why, and the owner of the guide decides whether it stays.

## Every rule is proven both ways

A rule nobody has seen fail is not a gate. Beside each rule is a table of small samples of source: one that keeps the rule and one that breaks it, with the line where the breakage is found. The tests run each sample through the rule, so a rule that stopped finding anything fails its own proof before it can pass the real code for the wrong reason. A rule that read no file at all also fails: a rule over nothing holds for nothing.

## How strict the rules are, and what they cannot see

A rule is written so that keeping its letter and breaking its intent fails too. The ways round that were found are each a proof in the rule's table.

- **Numbers.** The page prints the server's figure as it came and counts the rows it shows with `.length`. In any file that is not a test: no `-`, `*`, `/`, `%`, `++`, `+=` or `+` between values (`+` between words is a template string), no `Math`, `Number()`, `parseInt`, `parseFloat`, `toFixed` or `toLocaleString`, no rewriting of digits with `replace`, and from the workshop's `lib/format` only the helpers that make words or show a moment (the list is in `numbers.rules.ts`). One module steps a name by one, and only that: `lib/counting.ts` may write `place + 1` and `count - 1`, because those are places in a list the page shows and counters of its own requests, never a figure of the desk's. In it, another number (`n + 2`), two names (`a + b`) or a product fails; anywhere else `n + 1` fails as any sum does. No other file is exempt for its name.
- **Defaults.** A missing field is never filled in, in any file: not by `??` or `||` with `[]`, `{}`, a number or true/false (in the readers of the server's answer, any text too), not through a named constant, a ternary, a parameter default, or a `return []` from a `catch` or from the branch that says the value is absent.
- **Size.** A line is at most 160 characters wide, and a `.tsx` file holds one component, exported or not. A component has no `style` prop, and no array index is a React key, however the index is renamed (`const at = index`).
- **Types.** No `any`, no cast, no `!`, no `let late!: string`, no `@ts-ignore`. Only `api/` reads JSON (`JSON.parse`, `.json()`), so every answer goes through a reader from `unknown`; test code, which parses what a test double was sent, is the one place besides.
- **Files.** Every file of `app/frontend/src` is read, whatever its ending: `.ts`, `.tsx`, `.css` and `.json` have rules (a `.json` file must parse), and a file of any other ending fails. Test code is a file ending `.test.ts(x)` or one under the top folders `test`, `contract` and `rules` of an app, never any folder of that name.
- **Tests.** Every `it()` holds an `expect(...)` with a matcher on something the page did, or calls a helper named `expectX` or `assertX` that does. A check of a value the test wrote does not count (a literal, a sum, a `const` of one), nor a value against itself, nor one after a `return`. No `.only`, `.skip`, `.todo` or `.fails`, no skip option, no `context.skip()`, no `it.each([])`, no `it` or `expect` under another name, and no `setTimeout` however it is reached. Python tests are held the same way: no unittest skip, `skipTest`, `SkipTest` or `expectedFailure` (a variable that is merely called `skip` is none), no `load_tests`, a `time.sleep` only inside `wait_for` of `server_support.py`, the poller every test waits with, an assertion that can fail, not in a block that never runs and not after a `return`, and every method of a test class that is not a test is called by one. A test module, and a helper module of the tests, is at most 400 lines of code, so a file that grows is split by what it holds (the rules of the server's shape are the folder `app/backend/tests/shape/rules/`, a module for each family, with the test modules over it in `app/backend/tests/shape/`). The helpers of the tests are held to the rules of tests too: every file under `app/backend/tests/` is judged, in any folder, and so is a module straight in the repo's `tests/` that one of them imports, or such a helper imports in turn, found by reading the imports (`app/backend/tests/shape/rules/files.py`) and never by a name in a list, so a new helper is judged the day a test imports it (the search stops at the workshop's own two, whose imports are the workshop's), except for the size limits (the length of a test, of a helper and of a module, the number of parameters, the nesting): those do not hold for `support.py` and `server_support.py`, the workshop's own helpers as they shipped before this build, which Practice's tests call with the signatures they have. The tests keep the rules on types and safety too, so a test that casts or names another host fails.
- **Safety.** The one address a file may name is the page's own loopback address (`OWN_HOST` in `safety.rules.ts`). Stores, raw HTML, other hosts, `eval` and `new Function` or `window.Function` are found however they are written.
- **The server's layers.** Only the seam touches a file: an endpoint or a view imports none of `os`, `shutil`, `pathlib`, `tempfile`, `subprocess` or `premarket.core.atomic`, the app imports none of them but `pathlib` (the root folder comes in there, and the app names its own `dist`, as paths), and none of the three calls anything named `open`, `read_text`, `read_bytes`, `exists`, `is_file`, `is_dir`, `iterdir`, `glob`, `rglob`, `stat`, `write_*`, `unlink`, `mkdir`, `rename`, `replace`, `touch` or `rmtree`: a path is built and named there (`Path(...)`, `/`, `.parent`, `.resolve()`, `.name`), never opened or asked about. In `app/backend/desk` and `premarket/practice/child.py`: no `shell=True`, `os.system`, `os.popen`, `eval` or `exec`; a token, nonce or secret is made by `secrets` (no `random`, and none made by `uuid`, `time`, `hashlib` or `os.urandom`); and only the module that binds the server (`serve`) may import `urllib.request`, `http.client`, `socket`, `smtplib` or `ftplib`. The seam (`desk/sources/`, the sandbox copy and the desk log among it) imports nothing of `premarket/practice/`, nor a layer above it, in any form: `import`, `from ... import`, a relative import, `importlib.import_module` or `__import__` (a name the rule cannot read is a finding too). A function of the seam never answers `[]`, `{}`, `()` or `None` from inside an `except` (raise `Unreadable`), and `contextlib.suppress(Exception)` is a blind except. A layer in `LAYERS` that no module has fails.
- **What the page leaves out.** Limits 1, 2, 4, 5, 6, 7 and 10 are counted on every screen at every recorded moment that holds a whole page, as the screen opens, and each **Next 25** is pressed. The numbers are held once, in `MOST` of `simple.limits.ts`, beside the contract's sentence for each. 1: the bar's navigation has the three tabs of the desk and one button to the Engine room, or the five tabs of the Engine room and one button back, and nothing in the bar opens a menu. 2: one title, then the first answer, one sentence (or, when the server refused the answer the screen opens on, the server's message as recorded, word for word, with nothing added, dropped or put before it, and its sentences are not counted: the answer a screen opens on is the one `readBy` of `contract/test/facts.ts` names, and the refusal is read from the recording, never from a mark of the page). 4: a table or a list shows at most 25 rows; a **Next 25** stands under a full page, a table's page is 25, and pressing it shows the next rows and no more than it says. 5: a card (an `article`, a `dx-part`, Logs' `dx-lg-card`) has at most one main button (`btn-primary`) and two others of its own; a card inside it counts its own, and the buttons in a table's rows and its line of pages are the table's. 6: the middle column (the screen's body but its `aside`, the right column) shows at most 300 words of sentences on a morning whose recorded `morning.waiting.drafts` names a draft: a block of text counts whole when it holds a sentence end, a label, a badge, a heading or a clock's hours does not, and a table's cells, hints and screen-reader text are left out. 7: the middle column has at most six cards that no other card holds, the right column at most four. 10: nothing anywhere on the page is a select, a list of suggestions, a menu, a popup, a combobox or a disclosure (`details`, `summary`, `aria-expanded`). Limits 8 and 9 are read from the styles and the source. Limit 3 (nothing folded) is held by the design review, as the contract says, and limit 10 finds a fold wherever one is marked. The visible half of limit 8 (one element with the accent colour in a card) is not counted, on purpose: the rendered page does not mark the accent element (the accent is a CSS variable, which a test of the markup cannot see), so a count would have to invent the marker. A person reads it in the design review.

What no rule here can read, and a person must: a second count of the page's own beside one the server gave, a list that drops its rows and says nothing, and two words joined with `+` that are both variables (the rule takes them for a sum: write a template string).

## Add a rule

1. Say the rule in one sentence that a person can act on. The sentence is what a failure shows.
2. Write the finder next to the others: in `app/frontend/src/rules/*.rules.ts` or `practice-web/src/shared/rules/*.rules.ts` for the page, in the family module of `app/backend/tests/shape/rules/` that it belongs to for the server (`size.py`, `layers.py`, `hygiene.py`, `twice.py`, `safety.py`, `honest_tests.py` or `exceptions.py`), with its proofs in the same file. A finder returns every offender, each with its file, its line and what was found.
3. Add a kept sample and a broken sample, with the line, to the proof table of that file.
4. Run the rule over the real code. If it finds code that breaks it, that is the rule working: fix the code.
   A rule that judges one file alone also goes into `app/frontend/src/rules/judge.ts` (the page) or, for a server file, into `SERVER_RULES` or `TEST_FILE_RULES` in `app/backend/tests/shape/rules/judge.py`: the quality hook judges an edited file with those lists, so a rule that is in none of them is not said to the agent until the gates run.
5. Run `python3 scripts/check_dashboard.py --only <key>`, and add the rule to the table of this page when it opens a new gate.

## One source of truth

The gate `source` reads the layout of `practice-web/src` from one small table, `src/shared/rules/layout.ts`: the two places there (`src/shared/` and `src/practice/`), the design folder `src/shared/design/` with its one tokens file, and the folders whose parts each need a sample. A file of `src` that lies in neither place is itself a finding. The App's page is the third place, `app/frontend/src/`, and imports the shared code as `@shared`; `app/frontend/src/rules/boundaries.rules.ts` holds it to that (an import that leaves its `src` goes through `@shared` or `@contract`, never a relative path) and runs the shared rules of "nothing twice" over the App and the shared parts together. The rules:

- An app imports from shared, never from the other app, and shared imports from neither.
- No function, hook or component name is exported from two roots, and no function of six lines or more has the same body twice, whatever its variables are called.
- A style sheet outside the design folder says no colour, font or size of its own, and a custom property is defined in the tokens file only.
- Every component and hook of shared has a sample beside it, a test renders each sample, and a sample imports from shared and react only.
- On the server, no function of `app/backend/desk/` has the name and the body of one in `premarket/practice/`, the engine or another module of `desk/`.
- A guide quotes code from a file, and does not paste it: see below.

## The quality hook

`.claude/hooks/quality.py` says the rules to the agent while it works, and refuses a stop while the quick gates are red. It uses the code of the tests, never a copy of it, and it adds as little as it can to a machine that is busy. Only the owner edits it. It watches `app/backend` (Python), `app/frontend/src`, and, for the type check before a stop alone, the shared library and Practice's screens in `practice-web/src`. Its code is `.claude/hooks/quality.py` and `.claude/hooks/hooklib/quality_*.py`; `.claude/hooks/README.md` says how to try it. `python3 scripts/check_dashboard.py` holds the App all the same.

- **After an edit** (PostToolUse of Edit, Write, MultiEdit and NotebookEdit) of dashboard code, it judges that one file: a Python file by `judge_source` in `app/backend/tests/shape/rules/judge.py` (about 0.25 s), any file of `app/frontend/src`, whatever its ending, by `app/frontend/src/rules/judge.ts`, which node loads through Vite in `app/frontend/scripts/judge.run.mjs` (the file that starts the engine, `premarket/practice/child.py`, and the helpers of the tests are judged by the same rules as the dashboard's own) (about 1.3 s of CPU, no test runner, no build). An offender exits 2 with `path:line  the rule's sentence  (what was found)`. The rules that read other files (a copy of the engine's code, the layout of `src/shared`, what a page shows) are left to the gates. The TypeScript rules get 10 seconds; if they do not answer, the line says they are left to the stop check.
- **Before a stop** (Stop and SubagentStop), when the session edited dashboard code, it runs `python3 scripts/check_dashboard.py --only shape` for a Python file and `--only types` for a `.ts` or `.tsx` file (both when both). On this machine, `shape` took 8 s of CPU and `types` 44 s. A red gate refuses the stop with its last lines and the sentence that the agent may not say it is done while the check is red. Files as the last check found them are not checked again, and when the load is above two for each core the gates are left to the whole run, with a line that says so. Three holds in a session, then it is let go with one line saying it was let go red. A hold is counted before it is made, so a hook that cannot keep its count does not hold.
- **It never locks a session.** A check it cannot run (a file or node is not there, an error of its own, a timeout) exits 0 with one line on stderr. This is the opposite of the guard, which refuses when it cannot run. A file that is not dashboard code, and a session that edited none, exit 0 at once and run nothing. The one lookup is for a module straight in `tests/`: whether it is a helper depends on what the dashboard's tests import, so the hook reads their imports first (about 0.15 s, and the same again to judge a helper).
- **State** is one small file in the system's temporary folder, named by project and session. Nothing is written in the repo.

Register it in `.claude/settings.json` and in `workshop/start/.claude/settings.json` (the two are byte for byte the same). The `test ! -f` makes a copy of the settings that has no hook beside it a no-op: without it, `python3` on a missing file exits 2, which refuses every edit and every stop.

```json
"PostToolUse": [{
  "matcher": "Edit|Write|MultiEdit|NotebookEdit",
  "hooks": [{ "type": "command", "timeout": 30,
    "command": "test ! -f \"$CLAUDE_PROJECT_DIR\"/.claude/hooks/quality.py || python3 \"$CLAUDE_PROJECT_DIR\"/.claude/hooks/quality.py" }]
}]
```

Add this entry to `Stop`, after the one that runs `stop.py`, and as the only entry of a new `SubagentStop`:

```json
{ "hooks": [{ "type": "command", "timeout": 120,
  "command": "test ! -f \"$CLAUDE_PROJECT_DIR\"/.claude/hooks/quality.py || python3 \"$CLAUDE_PROJECT_DIR\"/.claude/hooks/quality.py" }] }
```

What it cannot see: an edit made through a shell (`sed`, a redirect) is not an edit tool; and inside this repo the guard lets the coding agent write only the borrow check and its test, so the first part fires there only once a person widens that. So in a session started in this repo it stays quiet until a person widens the guard for the dashboard's files: the second part checks only what the first part saw edited. A session started from a folder above the repo does not load this repo's settings, so the hook does not run there at all; that session is held by `.claude/rules/dashboard.md`, which loads when it touches these files, and by `python3 scripts/check_dashboard.py` itself. `tests/hooks/test_quality_hook.py` and `tests/hooks/test_quality.py` run the real script in a temporary project, with a copy of the App's rules and stand-ins for node and for the check.

## How a guide quotes a file

A fenced block of more than eight lines in a page of `docs/dashboard/` (the app's pages, at any depth) is a quote of a real file. The workshop's exercise pages (`docs/code-standards.md`, `docs/app.md` and the rest of `docs/`) are kept apart from the app and are not judged by the app's rules: the rule names the one folder, `APP_GUIDES` in `src/shared/rules/guides.ts`, and judges what lies in it. Its first line reads `quoted: path:first-last`, with the path from the root of the repo and the first and last line of the file that the block shows. The rest of the block is exactly those lines. The check reads the file and compares, so what a person copies from a guide is what is in the file. A block that is only shell commands, each line starting a command, needs no quote.

A quote of a path in a folder no agent reads (`evals/golden`, `evals/reference`, `feedback`, `docs/example-runs`, `workshop/finished`), or a path that leaves the repo, is refused without the file being read.
