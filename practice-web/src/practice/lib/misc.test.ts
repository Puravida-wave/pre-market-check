import { describe, expect, it } from 'vitest'
import type { ActivityEvent } from '../../shared/api/types'
import { backoffMs } from '../../shared/api/live'
import { agentKey, askWithVersion, mergeEvents, type RunSlot } from '../state/live'
import { real } from '../test/real'
import { actorLabel, atStory, capital, dateUtc, decidedBy, firstSentence, formatUtc, isBlocked, isHeld, isStopCheck, joinNatural, plural, roleWords, timeUtc } from '../../shared/lib/format'
import { displayPath, relativizePath, scrubPaths } from '../../shared/lib/paths'
import { FIRST_CHAPTER, chapterStart, formatRoute, parseHash } from './route'
import { isStateId, STATE_LABEL, STATE_ORDER } from '../../shared/lib/states'
import { createStore } from '../../shared/hooks/store'

describe('times are UTC with a Z', () => {
  it('shows the time of day, the date, or both', () => {
    expect(timeUtc('2026-11-04T07:22:40Z')).toBe('07:22:40Z')
    expect(dateUtc('2026-11-04T07:22:40Z')).toBe('2026-11-04')
    expect(formatUtc('2026-11-04T07:22:40Z')).toBe('2026-11-04 07:22:40Z')
  })

  it('moves an offset into UTC and reads a bare time as UTC', () => {
    expect(timeUtc('2026-11-04T09:00:00+02:00')).toBe('07:00:00Z')
    expect(timeUtc('2026-11-04T07:00:00')).toBe('07:00:00Z')
  })

  it('says nothing for what is not a time', () => {
    expect(timeUtc('')).toBe('')
    expect(timeUtc(null)).toBe('')
    expect(formatUtc('not a time')).toBe('')
  })
})

describe('no absolute path is ever shown', () => {
  it('cuts a path down to the part inside the repo', () => {
    expect(relativizePath('/Users/ana/Downloads/premarket-agent/runs/practice/evidence.json')).toBe('runs/practice/evidence.json')
    expect(relativizePath('C:\\Users\\ana\\premarket-agent\\inputs\\practice\\borrow_check.csv')).toBe('inputs/practice/borrow_check.csv')
    expect(relativizePath('/var/folders/x/y')).toBe('x/y')
  })

  it('cleans a sentence that has a path in it', () => {
    expect(scrubPaths('Could not read /Users/ana/code/premarket-agent/config/thresholds.json. Try again.')).toBe('Could not read config/thresholds.json. Try again.')
    expect(scrubPaths('Nothing to clean here: runs/practice/findings.json')).toBe('Nothing to clean here: runs/practice/findings.json')
    // A web address is left as it is: the install command of the readiness check must stay one a person can paste.
    expect(scrubPaths('macOS: `curl -fsSL https://claude.ai/install.sh | bash`. Windows: `irm https://claude.ai/install.ps1 | iex`.')).toBe(
      'macOS: `curl -fsSL https://claude.ai/install.sh | bash`. Windows: `irm https://claude.ai/install.ps1 | iex`.')
    expect(scrubPaths('Could not read C:\\Users\\ana\\premarket-agent\\config\\thresholds.json.')).toBe('Could not read config/thresholds.json.')
  })

  it('leaves a repo path alone and cuts an absolute one for display', () => {
    expect(displayPath('borrow_check.csv')).toBe('borrow_check.csv')
    expect(displayPath('/home/ana/repo/inputs/practice/borrow_check.csv')).toBe('inputs/practice/borrow_check.csv')
  })
})

describe('the seven states', () => {
  it('have fixed labels', () => {
    expect(STATE_ORDER).toHaveLength(7)
    expect(STATE_LABEL.missing_evidence).toBe('missing evidence')
    expect(isStateId('discrepancy')).toBe(true)
    expect(isStateId('finished')).toBe(false)
  })
})

describe('the hash router', () => {
  it('reads and writes a chapter with its task, and a chapter alone opens its first Try now task', () => {
    expect(parseHash('#/3/2')).toEqual({ view: 'chapter', chapter: 3, task: 2 })
    expect(parseHash('#/3')).toEqual({ view: 'chapter', chapter: 3, task: 1 })
    expect(parseHash('#/4')).toEqual({ view: 'chapter', chapter: 4, task: 2 })   // task 1 of chapter 4 is for later
    expect(parseHash('#/6')).toEqual({ view: 'chapter', chapter: 6, task: 2 })
    expect(formatRoute({ view: 'chapter', chapter: 7, task: 4 })).toBe('#/7/4')
    expect(parseHash(formatRoute({ view: 'chapter', chapter: 2, task: 3 }))).toEqual({ view: 'chapter', chapter: 2, task: 3 })
  })

  it('names the daily view, the board and the system view', () => {
    expect(parseHash('#/board')).toEqual({ view: 'board' })
    expect(formatRoute({ view: 'board' })).toBe('#/board')
    expect(parseHash('#/today')).toEqual({ view: 'today' })
    expect(parseHash('#/system')).toEqual({ view: 'system' })
    expect(formatRoute({ view: 'today' })).toBe('#/today')
    expect(formatRoute({ view: 'system' })).toBe('#/system')
  })

  it('names a step of the system view, and ignores a step that is not one of the 16', () => {
    expect(parseHash('#/system/7')).toEqual({ view: 'system', step: 7 })
    expect(parseHash('#/system/13')).toEqual({ view: 'system', step: 13 })
    expect(parseHash('#/system/16')).toEqual({ view: 'system', step: 16 })
    expect(formatRoute({ view: 'system', step: 7 })).toBe('#/system/7')
    expect(parseHash(formatRoute({ view: 'system', step: 4 }))).toEqual({ view: 'system', step: 4 })
    for (const hash of ['#/system/0', '#/system/17', '#/system/two', '#/system/2.5', '#/system/']) expect(parseHash(hash)).toEqual({ view: 'system' })
  })

  it('names the set up before the first chapter, with its five tasks', () => {
    expect(parseHash('#/0')).toEqual({ view: 'chapter', chapter: 0, task: 1 })
    expect(parseHash('#/0/3')).toEqual({ view: 'chapter', chapter: 0, task: 3 })
    expect(parseHash('#/0/5')).toEqual({ view: 'chapter', chapter: 0, task: 5 })
    expect(parseHash('#/0/6')).toEqual({ view: 'chapter', chapter: 0, task: 1 })
    expect(formatRoute({ view: 'chapter', chapter: 0, task: 4 })).toBe('#/0/4')
  })

  it('starts at the first chapter, and ignores what it cannot use', () => {
    expect(parseHash('')).toEqual(FIRST_CHAPTER)
    expect(parseHash('#/run/practice')).toEqual(FIRST_CHAPTER)
    expect(parseHash('#/9')).toEqual(FIRST_CHAPTER)
    expect(parseHash('#/-1/2')).toEqual(FIRST_CHAPTER)
    expect(parseHash('#/2/9')).toEqual({ view: 'chapter', chapter: 2, task: 1 })
    expect(parseHash('#/2/nonsense')).toEqual({ view: 'chapter', chapter: 2, task: 1 })
  })

  it('opens a task that is missing or out of range on the first Try now task of its chapter, and keeps a Try later task that is named', () => {
    expect(parseHash('#/4/9')).toEqual({ view: 'chapter', chapter: 4, task: 2 })
    expect(parseHash('#/6/0')).toEqual({ view: 'chapter', chapter: 6, task: 2 })
    expect(parseHash('#/4/1')).toEqual({ view: 'chapter', chapter: 4, task: 1 })
    expect(parseHash('#/6/1')).toEqual({ view: 'chapter', chapter: 6, task: 1 })
    expect([0, 1, 2, 3, 4, 5, 6, 7, 8].map((n) => chapterStart(n))).toEqual([1, 1, 1, 1, 2, 1, 2, 1, 1].map((task, n) => ({ view: 'chapter', chapter: n, task })))
  })

  it('keeps a task inside the chapter: chapter 1 has three, chapter 5 has four', () => {
    expect(parseHash('#/1/3')).toEqual({ view: 'chapter', chapter: 1, task: 3 })
    expect(parseHash('#/1/4')).toEqual({ view: 'chapter', chapter: 1, task: 1 })
    expect(parseHash('#/5/4')).toEqual({ view: 'chapter', chapter: 5, task: 4 })
  })
})

describe('the live connection', () => {
  it('waits 1 s, 2 s, 4 s, 8 s, then 15 s at most', () => {
    const none = () => 0.5
    expect([0, 1, 2, 3, 4, 5, 9].map((n) => backoffMs(n, none))).toEqual([1000, 2000, 4000, 8000, 15000, 15000, 15000])
  })

  it('adds a little jitter and never goes over the cap', () => {
    expect(backoffMs(0, () => 0)).toBe(850)
    expect(backoffMs(0, () => 1)).toBe(1150)
    expect(backoffMs(6, () => 1)).toBe(15000)
  })
})

describe('the activity feed', () => {
  const e = (seq: number): ActivityEvent => ({ seq, ts: '2026-11-04T07:00:00Z', source: 'hook', actor: 'agent', kind: 'read', text: `event ${seq}`, detail: null, blocked: false, scenario: null })

  it('drops an event it has seen, so either reading of "after" is safe', () => {
    const first = mergeEvents([], [e(1), e(2), e(3)])
    const again = mergeEvents(first, [e(3), e(4)])
    expect(again.map((x) => x.seq)).toEqual([1, 2, 3, 4])
    expect(mergeEvents(again, [e(2)])).toBe(again)
  })

  it('keeps the events in order and caps what it holds', () => {
    expect(mergeEvents([e(5)], [e(3), e(4)]).map((x) => x.seq)).toEqual([3, 4, 5])
    const many = mergeEvents([], Array.from({ length: 1700 }, (_, i) => e(i + 1)))
    expect(many).toHaveLength(1500)
    expect(many[many.length - 1]!.seq).toBe(1700)
  })
})

describe('the store', () => {
  it('tells listeners only when the state is replaced', () => {
    const store = createStore({ n: 1 })
    let calls = 0
    const stop = store.subscribe(() => calls++)
    store.set((s) => s)
    expect(calls).toBe(0)
    store.patch({ n: 2 })
    expect(store.get()).toEqual({ n: 2 })
    expect(calls).toBe(1)
    stop()
    store.patch({ n: 3 })
    expect(calls).toBe(1)
  })
})

describe('firstSentence', () => {
  it('cuts at the first full stop that ends a sentence', () => {
    expect(firstSentence('Blocked by the guard hook: only the engine commands may run. Anything else is refused.')).toEqual({
      head: 'Blocked by the guard hook: only the engine commands may run.', more: true,
    })
  })

  it('keeps a one-word opening sentence together with the next one', () => {
    expect(firstSentence('Blocked. Approving is a person\u2019s step. The agent has no way to approve.').head).toBe('Blocked. Approving is a person\u2019s step.')
  })

  it('does not cut inside a file name or a number', () => {
    expect(firstSentence('Cannot write premarket/cli/cli.py now. Try later.').head).toBe('Cannot write premarket/cli/cli.py now.')
    // Initials are not the end of a sentence: a name such as J.P. Morgan stays in one piece.
    expect(firstSentence('The engine says discrepancy (3:J.P. Morgan is discrepancy) but the finding says missing_evidence. Next.').head).toBe('The engine says discrepancy (3:J.P. Morgan is discrepancy) but the finding says missing_evidence.')
    expect(firstSentence('Ask J. Smith about it. Then wait.').head).toBe('Ask J. Smith about it.')
    expect(firstSentence('Limit is 1.5 times requested').more).toBe(false)
  })

  it('has no more when it is one sentence', () => {
    expect(firstSentence('Only one sentence.')).toEqual({ head: 'Only one sentence.', more: false })
    expect(firstSentence('')).toEqual({ head: '', more: false })
    expect(firstSentence(null)).toEqual({ head: '', more: false })
  })

  it('cuts a long run with no full stop at a word', () => {
    const out = firstSentence('word '.repeat(80), 60)
    expect(out.more).toBe(true)
    expect(out.head.length).toBeLessThanOrEqual(61)
    expect(out.head.endsWith('\u2026')).toBe(true)
  })
})

describe('when a run is asked for with its version', () => {
  const run = { version: 'v7' } as RunSlot['data']
  const slot = (key: string): RunSlot => ({ status: 'ready', data: run, error: null, agentKey: key })
  const working = { running: true, scenario: 'practice', started_at: 'x' }

  it('sends the version when nothing about the agent has changed', () => {
    expect(askWithVersion(slot('a'), 'a', false)).toBe('v7')
  })

  it('asks for the whole run when the agent started or stopped since, because the version does not move then', () => {
    expect(askWithVersion(slot(agentKey(working)), agentKey({ ...working, running: false }), false)).toBeUndefined()
  })

  it('asks for the whole run when forced, or when nothing is held', () => {
    expect(askWithVersion(slot('a'), 'a', true)).toBeUndefined()
    expect(askWithVersion(null, 'a', false)).toBeUndefined()
    expect(askWithVersion({ status: 'loading', data: null, error: null }, 'a', false)).toBeUndefined()
  })

  it('tells a running agent from a finished one', () => {
    expect(agentKey(working)).not.toBe(agentKey({ ...working, running: false }))
    expect(agentKey(null)).toBe('')
  })
})

describe('the small words every screen shares', () => {
  it('counts, joins and capitalises in the desk\'s way', () => {
    expect(plural(1, 'finding')).toBe('1 finding')
    expect(plural(2, 'finding')).toBe('2 findings')
    expect(plural(2, 'discrepancy', 'discrepancies')).toBe('2 discrepancies')
    expect(joinNatural([])).toBe('')
    expect(joinNatural(['a'])).toBe('a')
    expect(joinNatural(['a', 'b'])).toBe('a and b')
    expect(joinNatural(['a', 'b', 'c'])).toBe('a, b and c')
    expect(capital('missing evidence')).toBe('Missing evidence')
    expect(capital('')).toBe('')
  })

  it('knows a call the guard stopped, by the flag or by the kind', () => {
    expect(isBlocked({ actor: 'agent', blocked: true, kind: 'command' })).toBe(true)
    expect(isBlocked({ actor: 'agent', blocked: false, kind: 'blocked' })).toBe(true)
    expect(isBlocked({ actor: 'agent', blocked: false, kind: 'read' })).toBe(false)
  })

  it('tells the stop check holding a run from a call the guard stopped, and names the stop check in sentence case', () => {
    const held = real.activity.events.find((e) => e.actor === 'stop check' && e.kind === 'blocked')!
    const let_go = real.activity.events.filter((e) => e.actor === 'stop check' && e.kind === 'finish')
    const refused = real.activity.events.find((e) => e.kind === 'blocked' && e.actor !== 'stop check' && e.source === 'hook')!
    expect([isHeld(held), isBlocked(held), isStopCheck(held)]).toEqual([true, false, true])
    expect(let_go.length).toBe(2)
    expect(let_go.map((e) => [isHeld(e), isBlocked(e), isStopCheck(e)])).toEqual([[false, false, true], [false, false, true]])
    expect([isHeld(refused), isBlocked(refused)]).toEqual([false, true])
    expect(actorLabel('stop check')).toBe('Stop check')
    expect(actorLabel('systems-connectivity')).toBe('systems-connectivity')
    expect(actorLabel('Ana Ruiz')).toBe('Ana Ruiz')
  })
})

describe('who decided, and when', () => {
  it('says the person, the role they had saved and the time of the story, and leaves out what the record does not have', () => {
    expect(decidedBy('Ana Ruiz', 'AOMC analyst', '07:54')).toBe('Ana Ruiz, AOMC analyst, 07:54')
    expect(decidedBy('Ana Ruiz', '', '07:54')).toBe('Ana Ruiz, 07:54')
    expect(decidedBy('Ana Ruiz', 'AOMC analyst')).toBe('Ana Ruiz, AOMC analyst')
    expect(decidedBy('Ana Ruiz')).toBe('Ana Ruiz')
  })

  it('says a role by the desk\'s own label, and as the record has it when the desk does not list it', () => {
    const roles = { aomc_analyst: { label: 'AOMC analyst' } }
    expect(roleWords('aomc_analyst', roles)).toBe('AOMC analyst')
    expect(roleWords('Execution trader', roles)).toBe('Execution trader')
    expect(roleWords('aomc_analyst', undefined)).toBe('aomc_analyst')
    expect(roleWords('', roles)).toBe('')
  })

  it('says " at 07:46" for the time of the story a setting has, and nothing for one that has none', () => {
    expect(atStory('07:46')).toBe(' at 07:46')
    expect(atStory('')).toBe('')
    expect(atStory(undefined)).toBe('')
  })
})
