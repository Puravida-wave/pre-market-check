# The desk App

The pre-market desk's dashboard, as its own app: a FastAPI server (`app/backend`) and a React page (`app/frontend`). The engine in `premarket/` is
not part of it and does not import it. The behaviour to keep is in `docs/dashboard/contract.md`.

## Frontend (`app/frontend`)

React 19, TypeScript (strict), Vite, TanStack Query 5, React Router 8 (hash routes), Vitest with Testing Library and jsdom. The page's types come from the
server's OpenAPI document (`openapi/openapi.json`, through `npm run gen:api`); nothing is typed by hand twice.

### Run, test, build

Run these in `app/frontend`. Install with `env -u NODE_ENV npm install`: if your shell sets `NODE_ENV=production`, a plain `npm install` leaves out
the dev tools the build and the tests need. On Windows, clear `NODE_ENV` for that one command instead.

| Command | What it does |
|---|---|
| `./pm dev` (from the repo root) | The server and the page together for development, in one terminal (lines start `[api]` and `[web]`): the server restarts when a Python file changes, the page is on `127.0.0.1:5180`. Checks Python's packages, Node.js, npm and `node_modules` first and says the fix; Ctrl+C stops both. |
| `./pm start` (from the repo root) | Builds the page first when `dist/index.html` is missing or older than `src/`, `index.html`, `package.json` or the Vite config (it prints the build command), then starts the App and Practice as before. Without Node.js it starts with the build there is, or says to install it. |
| `npm run dev` | The dev server on `127.0.0.1:5180` (`DESK_DEV_PORT`), forwarding `/api` to the backend on `8810` (`DESK_API_PORT`). Never use 8800 or 8765. |
| `npm test` | Every test, once (`NODE_ENV=test`: the tests need the development build of React). |
| `npm run typecheck` | `tsc --noEmit`. Clean before any build. |
| `npm run build` | Type-check, then `vite build` into `app/frontend/dist`, which the backend serves when `dist/index.html` exists. |
| `npm run gen:api` | Writes `src/api/schema.d.ts` from `openapi/openapi.json`. Run it whenever the document changes; the type-check then shows what moved. |

### Where things are

```
src/
  app/          entry (main.tsx, start.tsx), providers, the router and its table of screens (screens.ts), the layout and the 60px bar (layout/)
  api/          the client of the server and what every screen reads or sends through it
  components/   parts that more than one area uses: QueryScreen, Part, DataTable, Paged, Modal
  features/     one folder for each area of the desk: one for each screen (board/ is Today, approvals/ is To decide, decisions/ is Record, run/, sources/ (the pattern), logs/,
                evals/, settings/), and one for each part the frame holds for every screen: file/ (the viewer), run-steps/ and terminal/ (the
                two panels), tools/ (the checks and the other tools, and what the last one said), who/ (who is at the page)
  lib/          small things with no screen in them: the open day, the page's clock, pages, row keys
  styles/       the App's own design tokens, beside the shared ones
  test/         what the tests stand on: the fake server, the page over it, answers, the stylesheet reader
  contract/     the join at the client: every screen drawn from what the real server answered, at every recorded moment
  rules/        the rules of the page's shape and the judge that runs them (docs/dashboard/harness.md)
```

`src/shared` of the Practice app (`practice-web/src/shared`) is used as it stands, through the alias `@shared/...` (the client of the server, the
design system's tokens and CSS, `Button`, `Dialog`, `ErrorState`, the words of `format`). `vite.config.ts` and `tsconfig.json` point the alias at it and make
every `react` import, from there too, resolve to this app's React. Nothing of it is copied.

### A feature, step by step

Copy `src/features/sources/`. A feature is a folder, and it is the only thing a screen's author touches, besides its row in `src/app/screens.ts`.

1. **The folder.** `src/features/<area>/`: `<Name>Screen.tsx` (exports `<Name>Screen`), its parts, its words (`xxxWords.ts`), its CSS, and its tests beside it.
   The screen is fetched on its own (a chunk). Register it with a row of `SCREENS` in `screens.ts`, where it stands in the order of the tabs
   (the bar's tabs and the router are both built from that list):
   `{ id: '<area>', label: '<Tab>', load: () => import('../features/<area>/<Name>Screen').then(({ <Name>Screen: Component }) => ({ Component })) }`.
2. **Reading.** A read is a function that returns `queryOptions`, and a hook that uses it:

   ```ts
   export function pipelineQuery(api: Api, day: string | undefined) {
     return queryOptions({
       queryKey: deskKey('pipeline', day ?? null),
       queryFn: ({ signal }) => api.get('/api/pipeline', { query: { day }, signal }),
     })
   }
   export const usePipeline = () => useQuery(pipelineQuery(useApi(), useDay()))
   ```

   - The key starts with `deskKey(...)`, so the page's watch of the server marks it out of date when the day moves; the screen then reads again by itself.
   - `api.get` and `api.post` are typed from the generated document: the path, `params`, `query`, `body` and the answer are checked. The answer is used as it
     is; there is no second reader. The server's sentence for a refusal is `error.message`.
   - A read that one feature uses lives in that feature (`features/<area>/queries.ts`); a read that two areas use lives in `src/api/` (`pipeline.ts`).
   - Types are named from the document: `type Pipeline = Schema<'Pipeline'>`. `schema.d.ts` is never edited.
   - The day is `useDay()` (`?day=` in the address, or none: the server then means the day the desk opened on). A file or a change that needs a day by name
     takes the `day` of the answer on screen.
3. **The screen.** `QueryScreen` gives the five states in words (first read, read with when, read again, failed with the server's sentence and Try again,
   and old data kept when a later read fails); give it the query, `what`, `title`, `answer` (the one sentence that comes first) and the body. `Part` is a
   card, `DataTable` is a table (25 rows, Next 25, a button only when its page has rows). The page computes nothing: words, counts and times are the
   server's, and a blank is "not recorded", never 0.
4. **Polling.** Most screens poll nothing: the page asks `GET /version` every 3 seconds, one at a time, none while the tab is hidden, and a new version
   makes every `deskKey` read read again. A screen that follows a run adds `refetchInterval: whileOn((data) => <the run is on>)` to its options: every
   2 seconds while the answer says so, never otherwise, and a hidden tab reads nothing.
5. **Changing.** `useChange((api, variables) => api.post('/api/checks', { body }))` returns a mutation: `mutate`, `isPending`, `error`. The token and the JSON
   header are the client's. A change is never sent twice by the page; when it worked every read is marked out of date; a refusal is an `ApiError` (use
   `isRefusal`) whose message is shown as it is.
6. **Opening a file.** `useOpenFile()({ day, file, line })` opens the viewer beside the page, read only.
7. **Style.** One CSS file for each component or feature, tokens only (`var(--space-3)`; no colour, no border, no outline of its own). `src/test/stylesheets.test.ts`
   reads every stylesheet in `src/` and fails on a token that does not exist, a colour, or a border.

### Tests of a feature

Tests are written first and seen to fail for the right reason. Put them beside the code (`Name.test.tsx`).

- **Screens:** `openApp({ hash: '/sources', search: '?day=best_case', answers })` draws the whole page (router, layout, providers) over a fake server and
  returns it. `answers` is a table of `'METHOD /api/path'` to a reply: `{ json }`, `{ status, json }` (a refusal is
  `{ status: 403, json: { error: { code, message } } }`), `{ json, delayMs }`, `'unreachable'`, or a function of the request. A request that nobody
  answered fails the test by name. The version is always answered.
- **Parts and hooks:** `pageOver(answers)` gives the providers over the same fake server (`wrapper`, `server`, `client`, `api`); use it with `render` or
  `renderHook`. `server.asked()` lists the requests as `METHOD /path?query`.
- **Answers:** one builder for each answer (`aPipeline`, `aFile`), typed with the generated types, so a change in the document breaks the builder first.
  A builder that only one feature uses goes in that feature's test folder (`features/<area>/test/answers.ts`); one that two areas use goes in `src/test/answers.ts`. Test-only code always lives in a `test/` folder.
- **Time:** `vi.useFakeTimers({ shouldAdvanceTime: true })` and `tick(ms)` from `src/test/time.ts`.
- **Checking a test:** change the code so the behaviour is wrong and see the test fail; a test that stays green proves nothing.

### The frame

`src/app/layout` draws the frame every screen stands in. A screen goes inside `<main>` and is told nothing of it.

- **The bar**, dark and 60px: the name; the mode as a badge, Sandbox or Real (in sandbox the bar is tinted, and the tab's title begins with the mode);
  one row of tabs, the desk's three (Today, To decide with the count of what waits for a person, made by the same function as Needs you on Today, and
  Record) or the Engine room's five (Run, Logs, Sources, Evals, Settings), by the screen on view, and one plain button that switches the row (Engine room,
  or Desk); on the desk, Processes, with how many run now; the open day and its trading date in words, as one button that opens the days; who you are,
  as initials, name and role (a press opens the form where a person says it; the page keeps nothing in the browser, so a reload asks again).
- **A name asked** (a tool's dialog, a decision, a note): through `features/who/NameAsk` and nothing else. It starts from the name said last and says,
  before the main button is pressed, whether the desk saved it, with the role, or that it did not, with a button that puts the form of who you are in the
  place of the form, inside the same dialog, and comes back with the name said. It only says: the server decides, and its refusal is still shown.
- **The run strip** under it, in the Engine room only, each value as the server says it: the run and its phase, the time the data is as of, when the code
  checks ran, the AI notes (when they were ready, or where the agents stand), the scheduler's next job and the pinned model; a day with no run says so.
  Its buttons open the panels over a screen: Run steps, from the right, Processes, and the Terminal, at the foot, which a second press hides with its
  lines kept. The desk's screens have no strip: each says how fresh its data is in the one line of `components/FreshnessLine.tsx`.
- **What the last tool said** (`features/tools`: the checks and the other tools), until it is dismissed or another tool starts.
- **What the server last said**: that the page lost it (with the time; what is shown is marked Old data and the bar tinted), that it is back, and its
  own sentence when it refused a poll.
- **The file viewer**, a drawer beside the page, read only, that any screen opens with `useOpenFile`.
<!-- The Processes panel: one line here when it lands (the coordinator adds it). -->

### The screens

In the order of the tabs: the desk's three, then the Engine room's five.

| Tab | What it shows |
|---|---|
| Today | The server's answer to whether each market can trade at its open; how fresh the data is, with Run the checks; one table of the markets in the order they open, each with its status, what stops it, its owner and its next step, and a panel for the market you press, with its checks and Hold or Trade; Needs you, which links to To decide; and each market's clock. |
| To decide | What waits for a person: every draft to decide and every explanation to confirm, in full, each with Approve and Reject with a reason. Nothing is sent. When nothing waits it says why, in the server's words. |
| Record | The audit trail: every decision on a draft, every answer to an explanation, every hold or trade and every note, newest first; what the decisions became; the memory a person approved. |
| Run | Six cards: the run's controls, the scheduler, the agents, the steps in their phases (a step's output opens in a dialog, at `#/run/<key>`), what the agents are doing now, and the agents' runs with the earlier ones under them. Read again every 2 seconds while the agents or a recheck work. |
| Logs | Everything that happened on the day as one table, oldest first; a row opens in a panel on the right, and the day's log can be exported for an audit. While the agents run it is read again every 2 seconds. Under it, the history kept for good. |
| Sources | Every input the run read: its name, how it is read, the time it is as of, its rows and its fingerprint. A click opens the rows. |
| Evals | The day's score against answers written first, line by line; the run's path check and number check; the AI grader's marks, as advice; every case under `inputs/`. |
| Settings | The limits with Set, the people and their roles, the days, the agent stage with its limits and the cost of a run, the harness, and in sandbox mode the copy's own tools; beside them, who owns the morning. |

A day with no run has, on Today and on Sources, a card that runs the checks (`features/tools/NoRun.tsx`).

## Backend (`app/backend`)

FastAPI 0.136, Starlette 1.1, uvicorn 0.42 (h11), Pydantic 2.12, Python 3.11, pytest, ruff. The package is `desk`: the whole server of the desk
dashboard. The engine (`premarket/`) is imported for its own logic and never copied; the engine never imports the App.

### Run, test, lint

From the repo root, a person sets nothing by hand: the engine's two verbs hand the terminal to the App (`premarket/cli/cli.py` starts
`python3 -m desk` in its place, with `app/backend` and the repo on its path).

| Command | What it does |
|---|---|
| `./pm dev [--real] [--day D]` (`python3 -m desk_dev`, launcher in `app/backend/desk_dev`) | The server with auto-reload on `127.0.0.1:8810` (`DESK_API_PORT`) and the page's dev server on `127.0.0.1:5180` (`DESK_DEV_PORT`), prints the address to open, sandbox unless `--real`. Never 8800 or 8765, and a taken port is refused, not moved. If either side stops, the other is stopped and it exits non-zero. macOS and Linux; Windows is not supported and it says so. |
| `python3 -m premarket start` (`./pm start`) | The same as the next line with Practice beside it, each on its own port with its own token; the App's address is the page that asks where you want to work. It builds the page first (`python3 -m desk_dev.build`, printed) when `dist/index.html` is missing or older than its sources. |
| `python3 -m premarket dashboard` (`./pm dashboard`) | The App in sandbox mode on `http://127.0.0.1:8800`, or the next free port up to 8820. Flags: `--real`, `--day D`, `--port N`, `--no-open`, `--root .`. |
| `python3 -m desk --port 8810` | The App itself, from the repo root once `app/backend` is installed (`python3 -m pip install -e "app/backend[dev]"`) or on `PYTHONPATH`. The same flags, and `--with-practice`. |
| `cd app/backend && PYTHONDONTWRITEBYTECODE=1 python3 -m pytest` | Every test. Most ask the App in-process (FastAPI's TestClient) and bind nothing; a test that starts a real server binds a port the system gives (port 0), never 8765 or 8800. |
| `cd app/backend && ruff check .` | Lint; `app/backend/pyproject.toml` holds the backend's own rules. |
| `PYTHONPATH=app/backend python3 -m desk.openapi > app/frontend/openapi/openapi.json`, then `cd app/frontend && npm run gen:api` | The API document and the page's types. `tests/join/test_openapi.py` fails when either is not what the models make. |

Ctrl+C, a plain kill (SIGTERM) and a closed terminal (SIGHUP) each stop the App the same way: the processes it started are stopped first, so a
request that waits on one is answered; then the requests under way finish; then the sandbox copy is removed. A kill -9 cannot be caught: its copy
then stays in the temp folder, `$TMPDIR/premarket_dashboard_<random>/`, until a person deletes it or the system empties the temp folder.

The App serves `app/frontend/dist` once `app/frontend/dist/index.html` exists; until then its page says how to build it.

### Where things are

Each layer imports only the ones below it: `api` and `core` speak HTTP, `services` change, `views` answer, `sources` touch files.

```
desk/
  main.py        python3 -m desk: create_app(settings, context=None), serve(), the ports, Practice beside it, the stop
  settings.py    one launch: root, mode (sandbox|real), port, token (new each launch), day, dist
  openapi.py     the API document, made from the routers with no launch behind it
  api/           one router an area, HTTP only; __init__.py lists the areas and puts every endpoint in the contract's order;
                 params.py holds the fields and the refusals the endpoints share
  core/          what every request passes and every endpoint shares
    wall.py        Host, the path, the page, the first value of a field, the page's rules on every answer, no CORS, a bug is a 500
    checks.py      what a change needs: Origin, X-App-Token, JSON, the body (ChangeBody); GET /session's same_origin
    changes.py     how an endpoint holds the copy: reading, changing, recording, replacing (the desk log's line comes first)
    errors.py      every error answers {"error": {"code", "message"}}: an ApiError, FastAPI's 404/405, a field it cannot read
    refusals.py    every refusal's words, once, and their counting on the desk log
    answers.py     JSON written by the engine's to_json and scrubbed of this machine
    page.py        the page and its bundle, the token in one <meta name="app-token">
    protocol.py    uvicorn's parser, whose own refusals take the refusal shape too
    context.py     the launch's context (DeskContext) and the `Context` dependency
    asked.py       the day a request names, judged in the engine's words, and the seam's refusals as answers
  services/      what a person changes: each calls the engine's own code
  views/         one answer an endpoint, built from what the seam says; a view opens no file and speaks no HTTP
  sources/       the seam: the only place that reads a file, starts a process or makes the sandbox copy
  schemas/       the response models, one module an area; common.py says how a model is written
tests/           pytest: one test_<area>.py an area and the launch (test_launch*.py, test_server.py), all in the first gate of
                 scripts/check_dashboard.py; a folder for each other gate of the server: attacks/, shape/, join/ (the contract), page/,
                 guard/, source/, principles/; gates/ (the script's own tests, in the first gate) and capture/ (the recordings);
                 ran.py fails a run in which a test did not run; stand_in.py is what the tests start in place of the agent and the scheduler
```

### An area, step by step

Copy `desk/api/board.py`, `desk/schemas/board.py`, `desk/views/board.py` and `tests/test_board.py`.

1. **The schema** (`desk/schemas/<area>.py`). One TypedDict for each object of the contract's row in
   `app/contract/keys.json`, each with `@with_config(STRICT)`. `"a?"` is `NotRequired[X]`, `"a|null"` is `X | None`, a leaf
   is the type its view gives it. Shapes two areas use are in `common.py`; add one there only when a second area needs it.
2. **The view** (`desk/views/<area>.py`): the answer, built from what `ctx.source` (the seam) says.
3. **The router** (`desk/api/<area>.py`). `router = APIRouter(prefix="/api", tags=["<area>"])`, and one plain `def` for each endpoint (the seam
   blocks, so FastAPI runs it in a worker thread):

   ```python
   @router.get("/board", responses=refusals(*A_DAY))
   def get_board(ctx: Context, day: Day = None) -> Board:
       """What the endpoint answers, in the contract's words."""
       with reading(ctx):
           named = day_named(ctx, day)
           return board_answer(from_seam(lambda: ctx.source.run.board(named)))
   ```

   - `ctx: Context` is the launch's context. Every field is `str | None` (`Day` and the others are in `desk/api/params.py`) and is judged in the
     engine's words (`desk/core/asked.py`), so FastAPI itself never refuses a field.
   - A read runs `with reading(ctx)`; a change takes `body: ChangeBody` and runs `with changing(ctx, body)` (or `recording`, `replacing`), never with a
     Pydantic body of its own. `tests/test_changes.py` fails a change route without it.
   - `responses=refusals(...)` names each refusal: `A_DAY` for a read of a day, `A_CHANGE` for a change, `A_DAYS_CHANGE` for a change that names a day.
   - The return annotation is the response model. An answer that does not fit it is a bug (500 `internal`, the traceback on the terminal).
4. **The lines.** Add the router to `AREAS` in `desk/api/__init__.py`, and each endpoint to `ORDER` where the contract's table has it.
5. **The tests** (`tests/test_<area>.py`), written first and seen to fail (a route that is not there answers 404 `not_found`):
   - the area's recorded answers: its moments in the capture (`tests/capture/`), recorded again with
     `cd app/backend && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:tests:../..:../../tests python3 -m capture`. The join
     (`tests/join/test_golden.py`) then holds each of them to the App's answer byte for byte, once a run;
   - the refusals and cases the recordings do not hold (a bad day name, a field named twice, a file outside the listing).
   - `tests/join/test_schemas.py` and `tests/test_api.py` take the new routes by themselves: the model is its contract row and fits every recorded answer, the
     endpoint is a contract row in the contract's order, a read writes nothing, and it was recorded.
6. **Done** when `python3 scripts/check_dashboard.py` passes (its gates run `pytest` and `ruff`), and the API document and the page's types have been
   written again.

### The server on the wire

- It answers HTTP/1.1, and every answer says `Connection: close`: one request a connection.
- Every answer, a refusal and a file of the bundle too, goes out with the wall's headers (`desk/core/wall.py`): no-store, nosniff, no referrer, no frame,
  the App's Content-Security-Policy, `Server: premarket-desk` and `Connection: close`. No CORS header ever goes out.
- Three kinds of request never reach the wall, so none is counted on the desk log (`desk/core/protocol.py`):
  - one uvicorn's parser cannot read (an HTTP/1.1 request with no Host, a Content-Length that is not a number or has more digits than Python turns
    into one, a byte that is not ASCII in the address) gets 400 `bad_request` "The request is not one this server understands." in the refusal shape,
    with the wall's headers;
  - one that is not whole within 30 seconds of its connection opening is closed without an answer;
  - one past 64 at once gets 503 `busy`, with the wall's headers.
- The JSON keys of an answer come in its response model's order.
- The endpoints, and the API document, are in the contract's order. The document is written by `desk.openapi` (above): the App serves no `/docs`,
  `/redoc` or `/openapi.json`.
- When it stops, it stops the processes it started before it waits for the requests under way, and removes the sandbox copy before it closes its
  socket.
