// Writes src/practice/test/real/*.json from a real run of the server on the practice morning, so the tests read the shapes the server really sends
// and cannot drift from them. Run it with `npm run fixtures` after the server's shapes change, then run the tests.
//
// It never touches the live repo: each scenario copies the repo to a temporary folder, starts the server there on a free port, drives the practice
// morning the way a room would, keeps what the server answered, and removes the copy. It calls no AI and never starts the agent: nothing here
// posts to /api/agent/start, and the one judge call goes to the repo's own stand-in (a command, not a model).
//
// Four mornings, because a saved run cannot be loaded over a decision:
//   the morning        who you are, the checks, the saved run, the hooks' own lines in the feed, a decision, a limit, the rule built, the 14:15 recheck,
//                      a score, a judge by the stand-in, the handover;
//   the late limit     the limit is set and the rule built first, then the saved run is loaded: its findings are out of date at once;
//   the explained away one finding of the saved run is called a known explanation in the copy, so the server has a downgrade to confirm;
//   the heartbeat      chapter 6's exercise as the room meets it: the saved run, the limit set after it, the London heartbeat changed to 0.5 and the number
//                      check run, then the heartbeat put back and the check run again.
import { spawn, spawnSync } from 'node:child_process'
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, relative, resolve, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const repo = resolve(here, '..', '..')
const out = resolve(here, '..', 'src', 'practice', 'test', 'real')

const SKIP = new Set(['node_modules', '.git', '__pycache__', 'runs', 'practice-web'])

const ANA = { name: 'Ana Ruiz', role: 'aomc_analyst', codes: true, by: 'Ana Ruiz' }
const TOM = { name: 'Tom Baker', role: 'execution_trader', codes: false, by: 'Tom Baker' }
const RUN = '/api/runs/practice'

mkdirSync(out, { recursive: true })
const kept = []

const wait = (ms) => new Promise((done) => setTimeout(done, ms))

/**
 * A copy of the repo in the workshop's start state, as the facilitator hands it out: no limit, no judge model of its own, the agent stage on,
 * no people yet. The repo may carry what someone set or changed while using the app (a limit, a recheck time, a test of their own), so the copy is
 * put back to the start by the repo's own reset, `lab workshop --yes`, run in the copy and never in the repo.
 */
function makeCopy() {
  const copy = mkdtempSync(join(tmpdir(), 'premarket-fixtures-'))
  cpSync(repo, copy, { recursive: true, filter: (path) => !relative(repo, path).split(sep).some((part) => SKIP.has(part)) })
  const reset = spawnSync('python3', ['-m', 'premarket', 'lab', 'workshop', '--root', copy, '--yes'], { cwd: copy, encoding: 'utf8' })
  if (reset.status !== 0) throw new Error(`The workshop start state could not be put in place in the copy: ${reset.stdout}${reset.stderr}`)
  return copy
}

/** Starts the real server in a fresh copy, hands the morning to `drive`, then stops the server and removes the copy. */
async function morning(drive) {
  const copy = makeCopy()
  const server = spawn('python3', ['-m', 'premarket', 'app', '--no-open', '--port', '0'], { cwd: copy, stdio: ['ignore', 'pipe', 'pipe'] })
  try {
    const base = await new Promise((done, fail) => {
      let said = ''
      const timer = setTimeout(() => fail(new Error(`The server did not say where it listens. It said: ${said}`)), 20000)
      const listen = (chunk) => {
        said += chunk
        const found = /http:\/\/localhost:(\d+)/.exec(said)
        if (found) {
          clearTimeout(timer)
          done(`http://127.0.0.1:${found[1]}`)
        }
      }
      server.stdout.on('data', listen)
      server.stderr.on('data', listen)
      server.on('exit', (code) => fail(new Error(`The server stopped with ${code}. It said: ${said}`)))
    })
    const token = (await (await fetch(`${base}/api/session`)).json()).token

    async function call(method, path, body) {
      const headers = method === 'GET' ? {} : { 'X-App-Token': token, 'Content-Type': 'application/json' }
      const answer = await fetch(`${base}${path}`, { method, headers, body: method === 'GET' ? undefined : JSON.stringify(body ?? {}) })
      return { status: answer.status, json: await answer.json().catch(() => null) }
    }
    function keep(name, answer, status = 200) {
      if (answer.status !== status) throw new Error(`${name}: the server answered ${answer.status}, not ${status}: ${JSON.stringify(answer.json)}`)
      writeFileSync(join(out, `${name}.json`), `${JSON.stringify(answer.json, null, 1)}\n`)
      kept.push(name)
      return answer.json
    }
    const api = {
      copy,
      call,
      get: (name, path, status) => call('GET', path, undefined).then((a) => keep(name, a, status)),
      send: (name, method, path, body, status) => call(method, path, body).then((a) => keep(name, a, status)),
      /** A step of the morning whose answer no test reads: it is done, and what it answered is not kept. */
      async step(method, path, body, status = 200) {
        const answer = await call(method, path, body)
        if (answer.status !== status) throw new Error(`${method} ${path}: the server answered ${answer.status}, not ${status}: ${JSON.stringify(answer.json)}`)
        return answer.json
      },
      python: (args) => spawnSync('python3', ['-m', 'premarket', ...args], { cwd: copy, encoding: 'utf8' }),
      /**
       * One call to a hook of the copy, the way Claude Code makes it for a run nobody watches: the call as JSON on stdin, the project folder in the
       * environment. It writes the hook's own line to the copy's activity log, which the server's feed reads. Returns the exit code: 2 is a refusal.
       */
      hook(file, call) {
        const done = spawnSync('python3', [join(copy, '.claude', 'hooks', file)], {
          cwd: copy, encoding: 'utf8', input: JSON.stringify({ cwd: copy, ...call }),
          env: { ...process.env, CLAUDE_PROJECT_DIR: copy, PREMARKET_HEADLESS: '1', PREMARKET_ACTIVITY: 'on' },
        })
        if (done.error) throw done.error
        return done.status
      },
      /** The feed, once the server has read the lines the hooks wrote: asked again until `ready` is true of what it holds. */
      async feed(ready) {
        for (let i = 0; i < 40; i++) {
          const page = await call('GET', '/api/activity?after=0')
          if (ready(page.json.events)) return page
          await wait(250)
        }
        throw new Error('The activity feed did not show the lines the hooks wrote.')
      },
      keep,
    }
    await drive(api)
  } finally {
    server.kill('SIGTERM')
    rmSync(copy, { recursive: true, force: true })
  }
}

/** The five lines of the answer key a person writes in chapter 5. */
const KEY = {
  expected_findings: [
    { name: 'UBS approval empty', state: 'missing_evidence', owner_contains: 'Broker', item_ids_any: ['3:UBS'] },
    { name: 'J.P. Morgan 0.80', state: 'discrepancy', owner_contains: 'Broker', item_ids_any: ['3:J.P. Morgan'] },
    { name: 'AAPL restriction not live', state: 'discrepancy', owner_contains: 'Execution desk', item_ids_any: ['6b:RI-000782'] },
    { name: 'London market data Critical alert', state: 'discrepancy', owner_contains: 'Platform Support', item_ids_any: ['5:XLON_MD_Primary'] },
    { name: 'US order router (ENG-003)', state: 'not_yet_due', owner_contains: 'ATI', item_ids_any: ['10:ENG-003', '5:ENG-003'] },
  ],
  expected_reviews: [],
  by: ANA.name,
}

/** A session of the agent writes the findings (the guard logs it), and the stop check is asked whether the run may end: the hook's own answer, 2 for a hold. */
const wroteFindings = (m, session) => m.hook('guard.py', { session_id: session, tool_name: 'Write', tool_input: { file_path: join(m.copy, 'runs', 'practice', 'findings.json'), content: '{}' } })
const askedToStop = (m, session) => m.hook('stop.py', { session_id: session, stop_hook_active: false })

/** A session that wrote the findings and never checked them: held three times, then let go with things unfinished. */
function heldThreeTimes(m, session) {
  if (wroteFindings(m, session) !== 0) throw new Error('The guard refused a write of the findings.')
  for (let i = 0; i < 3; i++) if (askedToStop(m, session) !== 2) throw new Error('The stop check did not hold the run.')
  if (askedToStop(m, session) !== 0) throw new Error('The stop check did not let the run go after three holds.')
}

/** Sets the limit and builds the borrow rule (chapter 3), then runs the checks again until the rule's own answer is on the board. */
async function limitAndRule(m) {
  await m.step('PUT', '/api/settings', { key: 'borrow.min_approval_ratio', value: 0.85, by: ANA.name, why: "The room's number" })
  for (const chapter of ['3', '4']) {
    m.python(['lab', 'solve', chapter, '--root', m.copy, '--yes'])
    await m.step('POST', `${RUN}/engine`, { until: 6, phase: 'auto', at: '07:45' })
    const board = await m.call('GET', '/api/board?day=practice')
    if (board.json.borrow.some((b) => b.bank === 'J.P. Morgan' && b.state === 'discrepancy')) return
  }
  throw new Error('The borrow rule did not give J.P. Morgan a discrepancy.')
}

// ---- the morning ------------------------------------------------------------------------------------------------------------------------
await morning(async (m) => {
  // Before anything has been done.
  await m.get('meta', '/api/meta')
  await m.get('desk-empty', '/api/desk')
  await m.get('controls-empty', '/api/controls')
  await m.get('run-none', RUN)
  await m.get('board-no-run', '/api/board?day=practice', 409)
  await m.get('settings-empty', '/api/settings')

  // Step 0: who you are, and that a role is saved by the person it is about.
  await m.step('PUT', '/api/desk', ANA)
  await m.send('desk', 'PUT', '/api/desk', TOM)
  await m.send('error-only-your-own-role', 'PUT', '/api/desk', { ...ANA, by: TOM.name }, 403)

  // Chapter 1 and 2: the checks at 07:45, with no limit set.
  await m.step('POST', `${RUN}/engine`, { until: 6, phase: 'auto', at: '07:45' })
  await m.get('run-checks', RUN)
  await m.get('board-checks', '/api/board?day=practice')
  await m.send('error-role-hold', 'POST', '/api/board/decision', { market: 'XLON', decision: 'hold', by: ANA.name }, 403)
  await m.step('POST', `${RUN}/approvals`, { draft: 'Broker.md', by: TOM.name, decision: 'approved', note: 'x' }, 403)

  // The saved run, loaded in the clean state: the number check passes, the path check fails one line on purpose.
  await m.send('use-saved', 'POST', `${RUN}/use-saved`, {})
  const saved = await m.get('run-saved', RUN)
  await m.get('board-saved', '/api/board?day=practice')

  // The path check over the saved run's calls: it works again, and says which line the saved run misses.
  await m.send('path', 'POST', `${RUN}/path`, {})

  // The hooks' own lines in the feed. A session that wrote the findings and never checked them is held three times and then let go, a session that
  // checked them last is let end, and a run nobody watches that reaches for what it may not is refused, each with the hook's own sentence.
  const refused = [
    { tool_name: 'Read', tool_input: { file_path: '/etc/hosts' } },
    { tool_name: 'Grep', tool_input: { pattern: 'AAPL' } },
    { tool_name: 'WebFetch', tool_input: { url: 'http://example.com' } },
    { tool_name: 'Task', tool_input: { subagent_type: 'stranger', description: 'look', prompt: 'look' } },
  ]
  for (const call of refused) if (m.hook('guard.py', { session_id: 'refused', ...call }) !== 2) throw new Error(`The guard let through ${call.tool_name}.`)
  heldThreeTimes(m, 'held')
  if (wroteFindings(m, 'checked') !== 0) throw new Error('The guard refused a write of the findings.')
  await wait(1100)
  await m.step('POST', `${RUN}/cite`, {})
  if (m.hook('guard.py', { session_id: 'checked', tool_name: 'Bash', tool_input: { command: 'python3 -m premarket cite practice' } }) !== 0) throw new Error('The guard refused the number check.')
  if (askedToStop(m, 'checked') !== 0) throw new Error('The stop check held a run whose last word was the number check.')
  await m.feed((events) => events.filter((e) => e.actor === 'stop check').length >= 5 && events.some((e) => e.kind === 'blocked' && e.text.includes('stranger')))
  await m.get('activity', '/api/activity?after=0')

  // A draft decided, a market decided, the answer key, the score, the judge.
  const broker = saved.drafts.find((d) => d.owner === 'Broker')
  await m.step('POST', `${RUN}/approvals`, { draft: broker.name, by: ANA.name, decision: 'approved', note: 'Checked against the file', sha256: broker.sha256 })
  await m.send('board-decided', 'POST', '/api/board/decision', { market: 'XLON', decision: 'hold', by: TOM.name })
  await m.send('error-nothing-to-decide', 'POST', '/api/board/decision', { market: 'XTKS', decision: 'hold', by: TOM.name }, 409)
  await m.step('PUT', '/api/answer-key/practice', KEY)
  await m.get('answer-key', '/api/answer-key/practice')
  await m.step('POST', `${RUN}/score`, {})
  const judgeFile = join(m.copy, 'config', 'judge.json')
  const standIn = join(m.copy, 'tests', 'fake_judge.py')
  if (existsSync(standIn)) {
    const judge = JSON.parse(readFileSync(judgeFile, 'utf8'))
    Object.assign(judge, { backend: 'command', runs: 2, command: ['python3', standIn, '--state', join(m.copy, 'judge-state')] })
    writeFileSync(judgeFile, JSON.stringify(judge, null, 2))
    await m.step('POST', `${RUN}/judge`, {})
  }
  await m.get('run-judged', RUN)
  await m.get('controls-chapters', '/api/controls')

  // Chapter 2 and 3: a recheck time and a limit, each under a name.
  await m.step('PUT', '/api/settings', { key: 'recheck.borrow_broker_side', value: 10, by: ANA.name, why: '' })
  await limitAndRule(m)
  await m.get('settings', '/api/settings')
  await m.get('controls-limit', '/api/controls')

  // The number check run again: the findings were written under other settings.
  await m.step('POST', `${RUN}/cite`, {})
  await m.get('run-out-of-date', RUN)
  await m.get('board-out-of-date', '/api/board?day=practice')
  // Broker's draft carries two findings that are out of date, so it is held and the server refuses it. The other drafts can be decided.
  await m.step('POST', `${RUN}/approvals`, { draft: 'Broker.md', by: ANA.name, decision: 'approved', note: 'x' }, 409)
  // A draft that is not the text the person opened: the digest they were shown no longer matches, so nothing is recorded.
  await m.send('error-draft-changed', 'POST', `${RUN}/approvals`, { draft: 'ATI.md', by: ANA.name, decision: 'approved', note: 'x', sha256: '0'.repeat(64) }, 409)

  // Chapter 7: the same files at 14:15.
  await m.step('POST', `${RUN}/recheck`, { at: '14:15' })
  await m.get('run-1415', RUN)
  await m.get('board-1415', '/api/board?day=practice')

  // Chapter 8.
  await m.send('handover', 'POST', '/api/handover', {})
  await m.get('controls-end', '/api/controls')
})

// ---- the late limit: the saved run loaded after the limit was set --------------------------------------------------------------------
await morning(async (m) => {
  await m.step('PUT', '/api/desk', ANA)
  await m.step('POST', `${RUN}/engine`, { until: 6, phase: 'auto', at: '07:45' })
  await limitAndRule(m)
  await m.send('use-saved-out-of-date', 'POST', `${RUN}/use-saved`, {})
  const late = await m.get('run-saved-out-of-date', RUN)
  await m.get('board-saved-out-of-date', '/api/board?day=practice')
  // Scored while two findings are out of date: the scorer counts that line as out of date, not as a miss.
  await m.step('PUT', '/api/answer-key/practice', KEY)
  await m.step('POST', `${RUN}/score`, {})
  await m.get('run-scored-out-of-date', RUN)
  // A draft that carries none of the out of date findings can be decided: the record says it was decided while they were out of date.
  const ati = late.drafts.find((d) => d.owner === 'ATI')
  await m.step('POST', `${RUN}/approvals`, { draft: ati.name, by: ANA.name, decision: 'approved', note: 'Read in full', sha256: ati.sha256 })
  await m.get('run-decided-out-of-date', RUN)
})

// ---- the explained away: a downgrade for a person to confirm ---------------------------------------------------------------------------
await morning(async (m) => {
  await m.step('PUT', '/api/desk', ANA)
  await m.step('POST', `${RUN}/engine`, { until: 6, phase: 'auto', at: '07:45' })
  await m.step('POST', `${RUN}/use-saved`, {})
  // The saved run explains nothing away. One finding of it is called a known explanation here, so that the server lists a downgrade.
  const file = join(m.copy, 'runs', 'practice', 'findings.json')
  const doc = JSON.parse(readFileSync(file, 'utf8'))
  const finding = doc.findings.find((f) => f.finding_id === 'F-14')
  Object.assign(finding, { state: 'known_explanation', explanation: 'The forecast desk confirmed that this alpha is not traded in Europe today.' })
  writeFileSync(file, `${JSON.stringify(doc, null, 2)}\n`)
  await m.step('POST', `${RUN}/cite`, {})
  const waiting = await m.get('run-explained', RUN)
  const item = waiting.explained[0]
  if (!item) throw new Error('The server listed nothing as explained away.')
  await m.send('confirmation', 'POST', `${RUN}/confirmations`, { item_id: item.item_id, by: ANA.name, decision: 'confirmed', note: 'The source says so', digest: item.digest })
  await m.get('run-confirmed', RUN)
})

// ---- the heartbeat: chapter 6's exercise, as the room does it --------------------------------------------------------------------------
await morning(async (m) => {
  await m.step('PUT', '/api/desk', ANA)
  await m.step('POST', `${RUN}/engine`, { until: 6, phase: 'auto', at: '07:45' })
  await m.step('POST', `${RUN}/use-saved`, {})
  await limitAndRule(m)
  // The London finding is F-12: its heartbeat is in the finding (a fact, the guess and the cited value) and in the draft to Platform Support.
  const found = join(m.copy, 'runs', 'practice', 'findings.json')
  const draft = join(m.copy, 'runs', 'practice', 'drafts', 'Platform Support.md')
  const originals = { found: readFileSync(found, 'utf8'), draft: readFileSync(draft, 'utf8') }
  const doc = JSON.parse(originals.found)
  const london = doc.findings.find((f) => f.finding_id === 'F-12')
  london.facts = london.facts.map((s) => s.replace('heartbeat is currently 1.00', 'heartbeat is currently 0.5'))
  london.hypotheses = london.hypotheses.map((s) => s.replace('heartbeat is now 1.00', 'heartbeat is now 0.5'))
  for (const c of london.citations) if (c.field === 'heartbeat_rate' && c.value === '1.00') c.value = '0.5'
  writeFileSync(found, `${JSON.stringify(doc, null, 2)}\n`)
  writeFileSync(draft, originals.draft.replace('Feed heartbeat is currently 1.00', 'Feed heartbeat is currently 0.5'))
  if (readFileSync(draft, 'utf8') === originals.draft) throw new Error('The heartbeat was not found in the draft to Platform Support.')
  await m.step('POST', `${RUN}/cite`, {})
  await m.get('run-heartbeat-changed', RUN)
  // Put back: the same bytes as before.
  writeFileSync(found, originals.found)
  writeFileSync(draft, originals.draft)
  await m.step('POST', `${RUN}/cite`, {})
  await m.get('run-heartbeat-restored', RUN)
})

console.log(`Wrote ${kept.length} files to ${relative(process.cwd(), out) || out}.`)
