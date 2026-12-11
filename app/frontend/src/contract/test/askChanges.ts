// The changes of the page, asked again the way a screen sends them. The tools (the checks, the agents, the scheduler, the sandbox) are the page's own
// table of starts, which makes the one call of each. The rest are the calls their forms make, written once here with the body typed by the server's document.
import { startsOf, type Start, type Starts } from '../../features/tools/toolCalls'
import type { Recorded } from './recorded'
import { maybe, maybeFlag, said, sentObject, word, type Ask } from './request'
import type { Api } from './theirs'

/** Starts a tool of the page and gives what it asks of the server: the call that the tool makes with the client. */
async function started(api: Api, day: string | undefined, start: (starts: Starts) => void): Promise<unknown> {
  const calls: Start['call'][] = []
  start(startsOf(day, (_tool, call) => { calls.push(call) }))
  const [call] = calls
  if (call === undefined) throw new Error('The tool began no call.')
  return call(api)
}

const by = (one: Recorded): string => said(one, 'by')
const day = (one: Recorded): string | undefined => maybe(one, 'day')
/** What a note is about, out of what was sent: a market or an item, and its id. */
const aboutOf = (one: Recorded) => ({ kind: word(one, 'kind', ['market', 'item'], sentObject(one).about), id: said(one, 'id', sentObject(one).about) })

const THE_TOOLS: Readonly<Record<string, Ask>> = {
  'POST /api/checks': (api, one) => started(api, day(one), (starts) => starts.runChecks(by(one), maybe(one, 'at') ?? null)),
  'POST /api/agents': (api, one) => started(api, day(one), (starts) => starts.runAgents(by(one))),
  'POST /api/agents/stop': (api, one) => started(api, day(one), (starts) => starts.stopAgents(by(one))),
  'POST /api/recheck': (api, one) => started(api, day(one), (starts) => starts.recheck(by(one))),
  'POST /api/scheduler/start': (api, one) => started(api, undefined, (starts) => starts.startScheduler(by(one))),
  'POST /api/scheduler/stop': (api, one) => started(api, undefined, (starts) => starts.stopScheduler(by(one))),
  'POST /api/tests/score': (api, one) => started(api, day(one), (starts) => starts.score(by(one))),
  'POST /api/tests/path': (api, one) => started(api, day(one), (starts) => starts.checkPath(by(one))),
  'POST /api/sandbox/saved-run': (api, one) => started(api, day(one), (starts) => starts.loadSavedRun()),
  'POST /api/sandbox/reset': (api, one) => started(api, undefined, (starts) => starts.reset(by(one))),
}

const THE_FORMS: Readonly<Record<string, Ask>> = {
  'POST /api/board/decision': (api, one) => api.post('/api/board/decision', {
    body: { day: day(one), market: said(one, 'market'), decision: word(one, 'decision', ['hold', 'trade']), by: by(one), digest: said(one, 'digest') },
  }),
  'POST /api/drafts/decision': (api, one) => api.post('/api/drafts/decision', {
    body: {
      day: day(one), draft: said(one, 'draft'), decision: word(one, 'decision', ['approved', 'rejected']), by: by(one), sha256: said(one, 'sha256'),
      note: maybe(one, 'note'),
    },
  }),
  'POST /api/explanations/decision': (api, one) => api.post('/api/explanations/decision', {
    body: {
      day: day(one), item_id: said(one, 'item_id'), decision: word(one, 'decision', ['confirmed', 'refused']), by: by(one), digest: said(one, 'digest'),
      note: maybe(one, 'note'),
    },
  }),
  'POST /api/notes': (api, one) => api.post('/api/notes', { body: { day: day(one), about: aboutOf(one), text: said(one, 'text'), by: by(one) } }),
  'PUT /api/desk': (api, one) => api.put('/api/desk', {
    body: { name: said(one, 'name'), role: said(one, 'role'), by: by(one), codes: maybeFlag(one, 'codes') },
  }),
  'PUT /api/settings': (api, one) => api.put('/api/settings', {
    body: { key: said(one, 'key'), value: said(one, 'value'), by: by(one), why: maybe(one, 'why') },
  }),
  'POST /api/terminal': (api, one) => api.post('/api/terminal', { body: { day: day(one), line: said(one, 'line'), by: by(one) } }),
}

export const CHANGES: Readonly<Record<string, Ask>> = { ...THE_TOOLS, ...THE_FORMS }
