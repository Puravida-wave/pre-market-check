// What GET /feedback answers, built for the tests of this feature, key for key as the server sends it. The practice morning's values are those of the
// recorded answers (contract/real/*.feedback.json); the typed builder breaks first when the server's document changes.
import type { Feedback, FeedbackDraft, FeedbackExplanation, FeedbackHold, FeedbackNote, Memory } from '../types'

const ANA = { by: 'Ana Ruiz', role: 'aomc_analyst' }

/** The approval that still covers the text of its draft. */
export const ATI_DECISION: FeedbackDraft = {
  draft: 'ATI.md', decision: 'approved', ...ANA, at: '2026-12-01T21:40:11Z', story_at: '07:54', note: 'Checked against the file.', standing: 'current',
  edited: false, text: null,
}

/** The rejection of a draft whose text changed after it. */
export const BROKER_DECISION: FeedbackDraft = {
  draft: 'Broker.md', decision: 'rejected', ...ANA, at: '2026-12-01T21:38:00Z', story_at: '07:53', note: 'UBS line has no source.', standing: 'changed',
  edited: false, text: null,
}

/** A decision on a draft whose record kept none of the keys it may lack: only the standing, which the server works out, is there. */
export const UNRECORDED_DRAFT: FeedbackDraft = {
  draft: null, decision: null, by: null, role: null, at: null, note: null, standing: 'current', edited: false, text: null,
}

/** An answer to an explanation whose record kept none of the keys it may lack. */
export const UNRECORDED_EXPLANATION: FeedbackExplanation = {
  item_id: null, finding_id: null, engine_state: null, decision: null, by: null, role: null, at: null, note: null, current: true,
}

/** A hold or trade whose record kept none of the keys it may lack. */
export const UNRECORDED_HOLD: FeedbackHold = { market: null, decision: null, by: null, role: null, at: null }

/** A note whose record kept none of the keys it may lack. */
export const UNRECORDED_NOTE: FeedbackNote = { id: null, about: null, text: null, by: null, role: null, at: null }

const DRAFTS: FeedbackDraft[] = [ATI_DECISION, BROKER_DECISION]

const EXPLANATIONS: FeedbackExplanation[] = [
  {
    item_id: '10:ENG-001', finding_id: 'F-04', engine_state: 'discrepancy', decision: 'confirmed', ...ANA, at: '2026-12-01T21:41:00Z', note: '', current: true,
  },
]

const HOLDS: FeedbackHold[] = [
  { market: 'XLON', decision: 'hold', by: 'Tom Baker', role: 'execution_trader', at: '2026-12-01T21:42:30Z', story_at: '07:55' },
]

const NOTES: FeedbackNote[] = [
  {
    id: 1, about: { kind: 'market', id: 'XLON' }, text: 'Platform Support called back.', by: 'Tom Baker', role: 'execution_trader', at: '2026-12-01T21:43:00Z',
  },
  { id: 2, about: { kind: 'item', id: '3:UBS' }, text: 'Chase UBS at 07:55.', ...ANA, at: '2026-12-01T21:44:00Z' },
  { id: 3, about: { kind: 'market', id: 'XLON' }, text: 'Still waiting.', by: 'Ben Okoye', role: null, at: '2026-12-01T21:45:00Z' },
]

const MEMORY: Memory = {
  example: false,
  issues: [
    {
      issue_id: 'M-1',
      item_ids: ['3:UBS'],
      text: 'UBS has not answered; recheck before 08:00.',
      source: { file: 'memory/practice.json', line: 4 },
      opened_on: '2026-11-03',
      recheck_before: '08:00',
      approved_by: 'Ana Ruiz',
      approved_at: '2026-11-03T16:00:00Z',
    },
  ],
}

/** The feedback of the practice morning: two decisions on drafts, one confirmation, one hold, three notes, one open issue. */
export const aFeedback = (feedback: Partial<Feedback> = {}): Feedback => ({
  day: 'practice',
  drafts: DRAFTS,
  explanations: EXPLANATIONS,
  hold_or_trade: HOLDS,
  notes: NOTES,
  folder: {
    files: [{ path: 'README.md', kind: 'other', format: 'text', bytes: 40, modified_at: '2026-12-01T21:00:00Z', day: null, too_big: false, problem: null }],
    left_out: 0,
  },
  problems: [],
  memory: MEMORY,
  learning: { cases: 3, proposals: [{ path: 'proposals/2026-12-01-borrow-followup.md', modified_at: '2026-12-01T22:10:00Z' }] },
  ...feedback,
})
