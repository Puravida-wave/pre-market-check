// What GET /morning answers, built for the tests of every screen that reads it (Today's results, To decide, the count of the To decide tab), key for
// key as the server sends it. The values are those of the practice morning's recorded answers (contract/real/*.morning.json).
import type { DecideDraft, DecideExplanation, Morning, MorningItem } from '../api/morning'

type MorningDay = Morning['morning']
type MorningMarket = MorningDay['markets'][number]

const market = (mic: string, region: string, phase: string, minutes: number | null, open: string | null): MorningMarket => ({
  mic, region, phase, minutes_to_open: minutes, open_utc: open, close_utc: null, captured_at_utc: '2026-11-04T07:45:00Z',
  connectivity_due: phase === 'pre_open' && minutes !== null && minutes <= 60, is_valid_day: true,
})

/** One thing one check judged, with the state code gave it. */
export const anItem = (item: Partial<MorningItem> & Pick<MorningItem, 'item_id'>): MorningItem => ({
  check_id: '5', check: 'Alerts', stream: 'x', state: 'discrepancy', observed: '', expected: '', owner: '', route_hint: null, blocking: null,
  needs_agent_review: false, sources: [], ...item,
})

export const ITEMS: MorningItem[] = [
  anItem({
    item_id: '5:XLON_MD_Primary', observed: 'Critical alert (Feed), not acknowledged', expected: 'acknowledged within 15 minutes', owner: 'Platform Support',
    sources: [{ file: 'alerts_check.csv', line: 2 }],
  }),
  anItem({
    item_id: '3:UBS', check_id: '3', check: 'Borrow', state: 'missing_evidence', observed: 'requested 42000000, approved is empty (no response)',
    owner: 'Broker', sources: [{ file: 'borrow_check.csv', line: 5 }],
  }),
  anItem({
    item_id: '5:ENG-003',
    state: 'not_yet_due',
    observed: 'Critical alert (Engine), not acknowledged',
    owner: 'ATI',
    sources: [{ file: 'alerts_check.csv', line: 6 }],
  }),
  anItem({ item_id: '1:7203.T', check_id: '1', check: 'Close prices', state: 'discrepancy', observed: 'Reuters 2895.0, others 2895.5', owner: '' }),
  anItem({ item_id: '1:BARC.L', check_id: '1', check: 'Close prices', state: 'discrepancy', observed: '', expected: '', owner: 'Execution desk' }),
]

export const MARKETS: MorningDay['markets'] = [
  market('XLON', 'EU', 'pre_open', 15, '2026-11-04T08:00:00Z'),
  market('XNAS', 'US', 'pre_open', 405, '2026-11-04T14:30:00Z'),
  market('XTKS', 'APAC', 'post_close', -465, '2026-11-04T00:00:00Z'),
]

export const DRAFTS: DecideDraft[] = [
  {
    name: 'Platform Support.md',
    owner: 'Platform Support',
    text: [
      '# Escalation draft — Platform Support', '', '**To:** Platform Support', '**Subject:** Critical XLON feed alert', '',
      '## What we checked', '', '- `alerts_check.csv:2` says the alert is not acknowledged', '',
    ].join('\n'),
    sha256: 'a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90',
    state: 'waiting',
    blocked: [],
    out_of_date_note: null,
    decision: null,
    marks: null,
  },
  {
    name: 'Broker.md',
    owner: 'Broker',
    text: '# Escalation draft — Broker\n\n**To:** Broker (J.P. Morgan, Goldman Sachs, UBS)\n**Subject:** UBS borrow response delayed\n',
    sha256: '0f1e2d3c4b5a69788796a5b4c3d2e1f00f1e2d3c4b5a69788796a5b4c3d2e1f0',
    state: 'waiting',
    blocked: ['The number check has not passed on the findings as they are now.'],
    out_of_date_note: null,
    decision: null,
    marks: {
      draft: 'Broker.md',
      sha256: '0f1e2d3c4b5a69788796a5b4c3d2e1f00f1e2d3c4b5a69788796a5b4c3d2e1f0',
      judged_at: '2026-12-01T21:37:00Z',
      model: 'claude-haiku-4-5',
      advisory: true,
      note: 'Advice only: a person decides.',
      status: 'graded',
      passed_all: false,
      errors: [],
      results: [
        { id: 'subject_actionable', verdict: 'pass', votes: { pass: 2, fail: 0 }, unanimous: true, reason: 'Clear.', quote: '' },
        { id: 'facts_cited', verdict: 'fail', votes: { pass: 0, fail: 2 }, unanimous: true, reason: 'One sentence has no source.', quote: '' },
      ],
    },
  },
  {
    name: 'ATI.md',
    owner: 'ATI',
    text: '# Escalation draft — ATI\n\n**To:** ATI\n',
    sha256: '5a4b3c2d1e0f98877665544332211000ffeeddccbbaa99887766554433221100',
    state: 'approved',
    blocked: [],
    out_of_date_note: null,
    decision: {
      decision: 'approved',
      by: 'Ana Ruiz',
      role: 'aomc_analyst',
      at: '2026-12-01T21:40:11Z',
      story_at: '07:54',
      note: 'Checked against the file.',
      standing: 'current',
    },
    marks: null,
  },
]

export const EXPLANATIONS: DecideExplanation[] = [
  {
    item_id: '10:ENG-001',
    engine_state: 'discrepancy',
    finding_id: 'F-04',
    explanation: 'The EU backup engine is not live. The release note says it is planned for next week (context/release_notes.md:12).',
    digest: 'digest-eng-001',
    state: 'waiting',
    confirmation: null,
  },
]

const morningOfTheDay = (day: Partial<MorningDay> = {}): MorningDay => ({
  day: 'practice',
  has_run: true,
  run_id: 'practice-20261201T213652Z',
  phase: 'auto',
  trading_date: '2026-11-04',
  markets: MARKETS,
  items: ITEMS,
  item_counts: { completed: 2, discrepancy: 3, not_yet_due: 1, missing_evidence: 1 },
  findings: [
    {
      finding_id: 'F-02',
      title: 'UBS has not answered',
      state: 'missing_evidence',
      owner: 'Broker',
      blocking: true,
      scope: 'borrow',
      observed: 'borrow_check.csv line 4: approved is empty.',
      expected: 'An approved amount for the request of 42000000.',
      facts: [{ text: 'borrow_check.csv line 4 has no approved amount.', sources: [{ file: 'borrow_check.csv', line: 4 }] }],
      guesses: [{ text: 'The response may still be on its way.', sources: [] }],
      explanation: 'UBS has not answered the request.',
      next_action: 'Broker asks UBS and checks again.',
      recheck: 'before 08:00',
      item_ids: ['3:UBS'],
    },
  ],
  drafts: [],
  explanations: [],
  waiting: { drafts: ['Platform Support.md', 'Broker.md'], explanations: ['10:ENG-001'] },
  scorecard: null,
  next_runs: [],
  agent_runs: [],
  notes: [],
  ...day,
})

/** The morning of the practice day: two drafts and one explanation wait, one draft is decided. */
export const aMorning = (morning: Partial<Morning> = {}): Morning => ({
  day: 'practice',
  version: 'v1',
  morning: morningOfTheDay(),
  run: { run_id: 'practice-20261201T213652Z', started_at: '2026-12-01T21:36:52Z', at: '07:45', phase: 'auto', until: 6 },
  agent: { state: 'not_started', reason: 'The agents have not started, so these are the findings of code alone.' },
  number_check: { status: 'none', sentence: 'The number check has not run.', failures: [] },
  changes: null,
  decide: { drafts: DRAFTS, explanations: EXPLANATIONS },
  threads: [{ id: 'T1', key: 'borrow_check.csv', item_ids: ['3:UBS'] }],
  problems: [],
  ...morning,
})

/** A day with no run: nothing was checked, nothing waits. */
export const aMorningWithNoRun = (): Morning => aMorning({
  morning: morningOfTheDay({
    has_run: false, run_id: null, phase: null, markets: [], items: [], item_counts: {}, findings: [], waiting: { drafts: [], explanations: [] },
  }),
  run: null,
  decide: { drafts: [], explanations: [] },
  threads: [],
})

/** The morning in which the text of one draft changed after a person opened it: a line was added, and so the fingerprint is another. */
export const withNewText = (name: string): Morning => aMorning({
  decide: {
    drafts: DRAFTS.map((draft) => (
      draft.name === name ? { ...draft, text: `${draft.text}\nA line added after it was opened.`, sha256: 'f'.repeat(64) } : draft
    )),
    explanations: EXPLANATIONS,
  },
})

/** The morning in which the agents explain one item in other words: its digest is another. */
export const withNewExplanation = (itemId: string): Morning => aMorning({
  decide: {
    drafts: DRAFTS,
    explanations: EXPLANATIONS.map((one) => (
      one.item_id === itemId ? { ...one, explanation: 'The agents now say something else.', digest: 'digest-eng-001-v2' } : one
    )),
  },
})
