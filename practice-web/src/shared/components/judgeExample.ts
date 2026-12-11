import type { Draft, DraftMarks, Judge } from '../api/types'

/** The fingerprint of the example draft: the judge's marks count for this exact text only. */
const TEXT_SHA = 'a1b2c3d4'

/** A draft as the server sends it, for the samples of the judge's report and note. */
export const DRAFT_EXAMPLE: Draft = {
  name: 'london',
  owner: 'Ana Silva',
  text: 'London: the feed is late. Item 3 needs a look.',
  sha256: TEXT_SHA,
  decision: null,
  marks: null,
  blocked: [],
  out_of_date_detail: [],
  out_of_date_note: null,
}

/** The marks the judge kept beside that draft: one question passed, one failed. */
export const MARKS_EXAMPLE: DraftMarks = {
  sha256: TEXT_SHA,
  status: 'graded',
  passed_all: false,
  errors: [],
  results: [
    { id: 'cites', verdict: 'pass', votes: { pass: 3, fail: 0 }, unanimous: true, reason: 'Each fact names its file.', quote: '' },
    { id: 'owner', verdict: 'fail', votes: { pass: 1, fail: 2 }, unanimous: false, reason: 'The owner is not the one in the routing table.', quote: 'Send this to the trader.' },
  ],
}

/** What the AI grader said of that draft, with how far it can be trusted: not at all yet. */
export const JUDGE_EXAMPLE: Judge = {
  scenario: 'practice',
  judged_at: '2026-12-08T07:50:00Z',
  backend: 'claude',
  model: 'the pinned model',
  runs: 3,
  rubric_version: '1',
  rubric_sha256: 'e5f6',
  prompt_sha256: '0a1b',
  calibration: { status: 'uncalibrated', overall_agreement: null, labelled_drafts: 0, checked_at: null },
  criteria: [
    { id: 'cites', question: 'Does each fact name its source?' },
    { id: 'owner', question: 'Is the owner the one in the routing table?' },
  ],
  drafts: [{ name: 'london', sha256: TEXT_SHA, status: 'graded', results: MARKS_EXAMPLE.results, passed_all: false, errors: [] }],
  summary: { drafts: 1, graded: 1, passed_all: 0, failed: 1, errors: 0, split: 0 },
  usage: { requests: 6, input_tokens: 4200, output_tokens: 310 },
}
