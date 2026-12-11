import { describe, expect, it, vi } from 'vitest'
import { createRealApi } from './client'
import { ApiError } from './errors'
import { createHttp, type Http } from './http'

const fakeHttp = (answer: unknown = { ok: true }) => {
  const request = vi.fn(async () => answer)
  return { http: { request, token: async () => 't' } as unknown as Http, request }
}

describe('the confirmations endpoint', () => {
  it('posts the answer to the explained item of the day, with the digest it was read at', async () => {
    const { http, request } = fakeHttp({ ok: true, record: { decision: 'confirmed' } })
    const body = { item_id: '3:Barclays', by: 'Ana Ruiz', decision: 'confirmed' as const, digest: 'd1' }
    await expect(createRealApi(http).confirmExplanation('lab day', body)).resolves.toEqual({ ok: true, record: { decision: 'confirmed' } })
    expect(request).toHaveBeenCalledWith('POST', '/api/runs/lab%20day/confirmations', { body, timeoutMs: undefined })
  })

  it('reads a run with no explained list as one with an empty list', async () => {
    const { http } = fakeHttp({ scenario: 'practice', version: 'v1', drafts: [{ name: 'a.md' }] })
    const run = await createRealApi(http).getRun('practice')
    expect(run).toMatchObject({ explained: [], drafts: [{ name: 'a.md', blocked: [] }] })
  })
})

describe('the terminal endpoint', () => {
  it('starts Claude Code by name, and the person\'s own shell with no command at all', async () => {
    const { http, request } = fakeHttp({ available: true, running: true, exit_code: null, command: 'claude' })
    const api = createRealApi(http)
    await api.startTerminal(120, 30, 'claude')
    expect(request).toHaveBeenLastCalledWith('POST', '/api/terminal/start', { body: { cols: 120, rows: 30, command: 'claude' }, timeoutMs: undefined })
    await api.startTerminal(120, 30)
    expect(request).toHaveBeenLastCalledWith('POST', '/api/terminal/start', { body: { cols: 120, rows: 30 }, timeoutMs: undefined })
  })
})

describe('the endpoints that need a name', () => {
  it('sends the name of the person with a cell, a reset and an answer key, and nothing to the job card', async () => {
    const { http, request } = fakeHttp({ ok: true, changed: [], restored: [] })
    const api = createRealApi(http)
    await api.putCell('practice', { path: 'borrow_check.csv', line: 3, column: 'ApprovedBorrowDollars', value: '', by: 'Ana Ruiz' })
    expect(request).toHaveBeenLastCalledWith('PUT', '/api/scenarios/practice/cell', { body: { path: 'borrow_check.csv', line: 3, column: 'ApprovedBorrowDollars', value: '', by: 'Ana Ruiz' } })
    await api.resetPractice('practice', 'Ana Ruiz')
    expect(request).toHaveBeenLastCalledWith('POST', '/api/scenarios/practice/reset', { body: { by: 'Ana Ruiz' }, timeoutMs: undefined })
    await api.putAnswerKey('practice', { expected_findings: [], expected_reviews: [] }, 'Ana Ruiz')
    expect(request).toHaveBeenLastCalledWith('PUT', '/api/answer-key/practice', { body: { expected_findings: [], expected_reviews: [], by: 'Ana Ruiz' } })
    expect('putCard' in api).toBe(false)
  })
})

describe('the ready endpoint', () => {
  it('asks whether this machine is ready, and asks again with fresh=1 when told to', async () => {
    const { http, request } = fakeHttp({ checks: [{ key: 'python3', ok: true, level: 'ok', text: 'Python 3.11.' }], summary: 'READY | python3 ok' })
    const api = createRealApi(http)
    await expect(api.ready()).resolves.toEqual({ checks: [{ key: 'python3', ok: true, level: 'ok', text: 'Python 3.11.' }], summary: 'READY | python3 ok' })
    expect(request).toHaveBeenLastCalledWith('GET', '/api/ready', expect.anything())
    await api.ready(true)
    expect(request).toHaveBeenLastCalledWith('GET', '/api/ready?fresh=1', expect.anything())
  })
})

describe('the source endpoint', () => {
  it('asks for a repo-relative path, encoded, and reads its lines', async () => {
    const { http, request } = fakeHttp({ path: 'config/thresholds.json', lines: ['{', '}'] })
    await expect(createRealApi(http).source('config/thresholds.json')).resolves.toEqual({ path: 'config/thresholds.json', lines: ['{', '}'] })
    expect(request).toHaveBeenCalledWith('GET', '/api/source?path=config%2Fthresholds.json', expect.anything())
  })
})

describe('the judge endpoint', () => {
  it('posts an empty body to the judge of the day, and waits long enough for the model', async () => {
    const { http, request } = fakeHttp({ ok: true, passed: false, report: 'One draft failed.', result: { scenario: 'lab day', drafts: [{ name: 'a.md' }] } })
    const out = await createRealApi(http).runJudge('lab day')
    expect(request).toHaveBeenCalledWith('POST', '/api/runs/lab%20day/judge', { body: {}, timeoutMs: 300000 })
    expect(out).toMatchObject({ ok: true, passed: false, report: 'One draft failed.', result: { drafts: [{ name: 'a.md', results: [], errors: [] }] } })
  })

  it('over the wire, sends the post to the judge path with the token, and passes a 409 on with its plain message', async () => {
    const said = 'The judge could not start. Sign in to Claude first.'
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ error: { code: 'judge_failed', message: said } }), { status: 409, headers: { 'Content-Type': 'application/json' } }))
    const api = createRealApi(createHttp({ fetch: fetchMock as unknown as typeof fetch, metaToken: () => 'tok' }))
    const error = await api.runJudge('practice').catch((e) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 409, code: 'judge_failed', message: said })
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(url).toBe('/api/runs/practice/judge')
    expect(init).toMatchObject({ method: 'POST', body: '{}' })
    expect((init.headers as Record<string, string>)['X-App-Token']).toBe('tok')
  })

  it('reads a run the judge has not graded as one with no judge', async () => {
    const { http } = fakeHttp({ scenario: 'practice', version: 'v1' })
    expect(await createRealApi(http).getRun('practice')).toMatchObject({ judge: null })
  })
})

describe('the path endpoint', () => {
  it('posts an empty body to the path check of the day', async () => {
    const { http, request } = fakeHttp({ ok: true, passed: false, report: '# Path check: lab day', result: { scenario: 'lab day', checks: [{ id: 'own_lane', passed: false }] } })
    const out = await createRealApi(http).runPath('lab day')
    expect(request).toHaveBeenCalledWith('POST', '/api/runs/lab%20day/path', { body: {}, timeoutMs: 120000 })
    expect(out).toMatchObject({ ok: true, passed: false, result: { checks: [{ id: 'own_lane', passed: false, evidence: [] }], summary: { failed: 1 } } })
  })

  it('over the wire, sends the post to the path of the day with the token, and passes a 409 on with its plain message', async () => {
    const said = 'The path could not be checked: No session in runs/.activity.jsonl worked on practice. Run the agent on that day first.'
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ error: { code: 'path_failed', message: said } }), { status: 409, headers: { 'Content-Type': 'application/json' } }))
    const api = createRealApi(createHttp({ fetch: fetchMock as unknown as typeof fetch, metaToken: () => 'tok' }))
    const error = await api.runPath('practice').catch((e) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 409, code: 'path_failed', message: said })
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(url).toBe('/api/runs/practice/path')
    expect(init).toMatchObject({ method: 'POST', body: '{}' })
    expect((init.headers as Record<string, string>)['X-App-Token']).toBe('tok')
  })

  it('reads a run from before the path check as one with no path and no history', async () => {
    const { http } = fakeHttp({ scenario: 'practice', version: 'v1' })
    expect(await createRealApi(http).getRun('practice')).toMatchObject({ path: null, history: [] })
  })
})

describe('the endpoints of the practice morning', () => {
  it('runs the checks at the day clock when no time is given, and at a time when one is', async () => {
    const { http, request } = fakeHttp()
    await createRealApi(http).runEngine('practice')
    expect(request).toHaveBeenLastCalledWith('POST', '/api/runs/practice/engine', { body: { until: 6, phase: 'auto' }, timeoutMs: 120000 })
    await createRealApi(http).runEngine('practice', '14:15')
    expect(request).toHaveBeenLastCalledWith('POST', '/api/runs/practice/engine', { body: { until: 6, phase: 'auto', at: '14:15' }, timeoutMs: 120000 })
  })

  it('rechecks at a time, and starts the full run, and checks the numbers', async () => {
    const { http, request } = fakeHttp()
    await createRealApi(http).recheck('practice', '14:15')
    expect(request).toHaveBeenLastCalledWith('POST', '/api/runs/practice/recheck', { body: { at: '14:15' }, timeoutMs: 120000 })
    await createRealApi(http).startAgent('practice')
    expect(request).toHaveBeenLastCalledWith('POST', '/api/agent/start', { body: { scenario: 'practice', mode: 'run' }, timeoutMs: undefined })
    await createRealApi(http).runCite('practice')
    expect(request).toHaveBeenLastCalledWith('POST', '/api/runs/practice/cite', { body: {}, timeoutMs: 60000 })
  })

  it('reads the settings, and a limit nobody has set has no value and no name', async () => {
    const { http } = fakeHttp({ settings: [{ key: 'borrow.min_approval_ratio', label: 'Lowest share of a borrow request you accept', value: null, set_by: null, file: 'config/thresholds.json' }, 'junk'] })
    const [limit, ...rest] = await createRealApi(http).settings()
    expect(limit).toMatchObject({ key: 'borrow.min_approval_ratio', value: null, set_by: '', set_at: '', why: '' })
    expect(rest).toEqual([])
  })

  it('writes a setting with the name of the person', async () => {
    const { http, request } = fakeHttp({ key: 'borrow.min_approval_ratio', label: 'Limit', value: 0.85, set_by: 'Ana Ruiz', set_at: '2026-11-30T07:46:00Z', why: '', file: 'config/thresholds.json' })
    const body = { key: 'borrow.min_approval_ratio', value: 0.85, by: 'Ana Ruiz' }
    await expect(createRealApi(http).putSetting(body)).resolves.toMatchObject({ value: 0.85, set_by: 'Ana Ruiz' })
    expect(request).toHaveBeenCalledWith('PUT', '/api/settings', { body })
  })

  it('reads the schedule with the next runs in the zone of the schedule, and says when it is only the example', async () => {
    const schedule = fakeHttp({ day: 'practice', timezone: 'UTC', is_example: true, jobs: [{ name: 'London', at: '07:00', steps: ['run', 'agent'] }], next: [{ job: 'London', at: '2026-12-01T07:00:00Z', local: 'Tue 1 Dec 07:00 UTC' }], last: [{ job: 'London', outcome: 'ok' }] })
    await expect(createRealApi(schedule.http).schedule()).resolves.toEqual({ jobs: [{ name: 'London', at: '07:00', steps: ['run', 'agent'] }], next: [{ job: 'London', at: '2026-12-01T07:00:00Z', local: 'Tue 1 Dec 07:00 UTC' }], is_example: true })
    expect(schedule.request).toHaveBeenCalledWith('GET', '/api/schedule', { timeoutMs: undefined })
  })

  it('reads what waits today, and counts it itself when the server leaves the number out', async () => {
    const today = fakeHttp({ waiting: 3, drafts: [{ name: 'Broker.md', state: 'waiting' }], to_confirm: [{ item_id: '3:UBS' }], next_run: { job: 'London', at: '2026-12-01T07:00:00Z', local: 'Tue 1 Dec 07:00 UTC' } })
    await expect(createRealApi(today.http).today()).resolves.toMatchObject({ waiting: 3, drafts: [{ name: 'Broker.md' }], to_confirm: [{ item_id: '3:UBS' }], next_run: { job: 'London' } })
    const bare = fakeHttp({ drafts: [{ name: 'a.md' }, { name: 'b.md' }], to_confirm: [{ item_id: '3:UBS' }] })
    await expect(createRealApi(bare.http).today()).resolves.toMatchObject({ waiting: 3, next_run: null })
  })

  it('writes the schedule and the handover', async () => {
    const { http, request } = fakeHttp({ jobs: [], next: [] })
    const body = { jobs: [{ name: 'London', at: '07:00', steps: ['run'] }], by: 'Ana Ruiz' }
    await createRealApi(http).putSchedule(body)
    expect(request).toHaveBeenLastCalledWith('PUT', '/api/schedule', { body })
    await createRealApi(http).writeHandover()
    expect(request).toHaveBeenLastCalledWith('POST', '/api/handover', { body: {}, timeoutMs: undefined })
  })
})

describe('the run endpoint and the time of day', () => {
  it('asks for the run judged at a time of day, with the version it holds, and for the latest with neither', async () => {
    const { http, request } = fakeHttp({ scenario: 'practice', version: 'v1@07:45' })
    const api = createRealApi(http)
    await api.getRun('practice')
    expect(request).toHaveBeenLastCalledWith('GET', '/api/runs/practice', expect.anything())
    await api.getRun('practice', 'v1')
    expect(request).toHaveBeenLastCalledWith('GET', '/api/runs/practice?version=v1', expect.anything())
    await api.getRun('practice', undefined, '07:45')
    expect(request).toHaveBeenLastCalledWith('GET', '/api/runs/practice?at=07%3A45', expect.anything())
    await api.getRun('practice', 'v1@07:45', '07:45')
    expect(request).toHaveBeenLastCalledWith('GET', '/api/runs/practice?version=v1%4007%3A45&at=07%3A45', expect.anything())
  })
})

describe('the saved run endpoint', () => {
  it('loads the saved run of the day and answers nothing: what the number check and the path check say of it is in the run', async () => {
    const { http, request } = fakeHttp({ ok: true, loaded: ['findings.json'], cite_passed: true, path_passed: false })
    await expect(createRealApi(http).loadSavedRun('practice')).resolves.toBeUndefined()
    expect(request).toHaveBeenLastCalledWith('POST', '/api/runs/practice/use-saved', { body: {}, timeoutMs: 120000 })
  })
})

describe('the stream of events', () => {
  const listen = () => {
    const heard = new Map<string, (event: MessageEvent<string>) => void>()
    class FakeSource {
      onopen: (() => void) | null = null
      onerror: (() => void) | null = null
      constructor(readonly url: string) {}
      addEventListener(name: string, fn: (event: MessageEvent<string>) => void) { heard.set(name, fn) }
      close() { /* nothing to close */ }
    }
    vi.stubGlobal('EventSource', FakeSource)
    const handlers = { onOpen: vi.fn(), onError: vi.fn(), onChange: vi.fn(), onActivity: vi.fn(), onAgent: vi.fn(), onTerminal: vi.fn(), onReset: vi.fn() }
    createRealApi(fakeHttp().http).openEvents(handlers)
    return { handlers, send: (name: string, data: string) => heard.get(name)?.({ data } as MessageEvent<string>) }
  }

  it('tells the page that the app was reset, with the number the feed goes on from', () => {
    const { handlers, send } = listen()
    send('reset', '{"next": 41}')
    expect(handlers.onReset).toHaveBeenCalledTimes(1)
    expect(handlers.onActivity).not.toHaveBeenCalled()
    vi.unstubAllGlobals()
  })

  it('tells the page of a reset whatever the event carries, even nothing it can read', () => {
    const { handlers, send } = listen()
    send('reset', '')
    send('reset', 'not json')
    expect(handlers.onReset).toHaveBeenCalledTimes(2)
    vi.unstubAllGlobals()
  })

  it('hands an activity event to the feed, and not to the reset', () => {
    const { handlers, send } = listen()
    send('activity', '{"seq": 7, "text": "ran python3 -m premarket run practice"}')
    expect(handlers.onActivity).toHaveBeenCalledWith({ seq: 7, text: 'ran python3 -m premarket run practice' })
    expect(handlers.onReset).not.toHaveBeenCalled()
    vi.unstubAllGlobals()
  })
})
