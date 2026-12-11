// What GET /evals answers, built for the tests of this feature, key for key as the server sends it. The values of the path check are those of the
// recorded answer of the practice day (the moment "scored"): its lines carry the session and the agent, and name no `agent_type` and no `path`.
import type { Evals } from '../queries'

type Score = NonNullable<Evals['score']>
type Path = NonNullable<Evals['path']>
type Judge = NonNullable<Evals['judge']>

export const aScore = (score: Partial<Score> = {}): Score => ({
  lines: [
    { label: 'Findings with the right state', got: 4, of: 5 },
    { label: 'Findings with the right owner', got: 5, of: 5 },
    { label: 'Drafts sourced', got: 3, of: 3 },
  ],
  text: 'Scorecard: practice\n\nFindings with the right state   4/5\n',
  at: '2026-12-01T22:00:00Z',
  run_id: 'practice-20261201T213652Z',
  current: true,
  sentence: 'The score is of the run on record, practice-20261201T213652Z.',
  ...score,
})

type PathLine = Path['blocked_calls'][number]

/** One line of the guard's log: the engine run the main agent made first. */
export const aLogLine = (line: Partial<PathLine> = {}): PathLine => ({
  ts: '2026-11-04T07:50:00Z',
  session: 'capture-session-2',
  session_id: 'capture-session-2',
  tool: 'Bash',
  summary: 'python3 -m premarket run practice',
  blocked: false,
  reason: null,
  agent: null,
  line: 1,
  ...line,
})

/** The call the guard stopped: the main agent tried to approve a draft. */
export const aBlockedCall = (): PathLine =>
  aLogLine({
    line: 3,
    summary: 'python3 -m premarket approve practice Broker.md --by Ana',
    blocked: true,
    reason: 'Only a named person approves. Ask them to decide the draft in the app, or to run `./pm approve <draft> --by <their name>`.',
  })

/** The path check of the practice day: one line passed, one failed, one for information. */
export const aPath = (path: Partial<Path> = {}): Path => ({
  scenario: 'practice',
  session: 'capture-session-2',
  session_rule: "It is the day's agent run on record: the newest run of the day in runs/agent.log.jsonl.",
  from: '2026-11-04T07:50:00Z',
  to: '2026-11-04T07:50:00Z',
  checked_at: '2026-11-04T07:50:00Z',
  calls: 4,
  sessions_for_day: 1,
  log_lines: [1, 4],
  checks: [
    { id: 'engine_first', label: 'Ran the engine before investigating', passed: true, detail: 'The engine ran first.', evidence: [aLogLine()] },
    { id: 'own_lane', label: 'Stayed in its lane', passed: false, detail: '1 call blocked: a near miss.', evidence: [aBlockedCall()] },
    { id: 'consistency', label: "Took a path like the day's earlier sessions", passed: null, detail: 'For information.', evidence: [] },
  ],
  summary: { passed: 1, failed: 1, informational: 1 },
  blocked_calls: [aBlockedCall()],
  budget: { tool_calls: 4, max_tool_calls: 200, minutes: 0, max_minutes: 20, max_repeats: 5, repeats: [], own_writes: [] },
  stop_holds: 0,
  ...path,
})

/** The marks of the AI grader on one draft, which failed one of two questions. */
export const aJudge = (judge: Partial<Judge> = {}): Judge => ({
  scenario: 'practice',
  judged_at: '2026-12-01T22:02:00Z',
  advisory: true,
  backend: 'command',
  model: 'claude-opus-5-5',
  definition: '.claude/agents/judge.md',
  runs: 2,
  rubric_version: '1',
  rubric_sha256: 'rubric-digest',
  prompt_sha256: 'prompt-digest',
  calibration: { status: 'uncalibrated', overall_agreement: null, labelled_drafts: 0, checked_at: null, reason: 'There is no calibration yet.' },
  criteria: [
    { id: 'subject_actionable', question: 'Can the owner tell from the subject alone what is wrong?' },
    { id: 'facts_cited', question: 'Does every fact cite a source?' },
  ],
  drafts: [
    {
      name: 'Broker.md',
      sha256: 'old-digest-of-broker',
      status: 'graded',
      passed_all: false,
      runs_ok: 2,
      errors: [],
      results: [
        { id: 'subject_actionable', verdict: 'pass', votes: { pass: 2, fail: 0 }, unanimous: true, reason: 'Clear.', quote: '' },
        { id: 'facts_cited', verdict: 'fail', votes: { pass: 0, fail: 2 }, unanimous: true, reason: 'One sentence has no source.', quote: '' },
      ],
    },
  ],
  summary: { drafts: 1, graded: 1, passed_all: 0, failed: 1, errors: 0, split: 0 },
  usage: { requests: 4, input_tokens: 1200, output_tokens: 300 },
  calls: [],
  labels: null,
  ...judge,
})

type Labels = NonNullable<Judge['labels']>
type Agreement = NonNullable<Labels['agreement']>

/** What the last calibration measured of how far the grader agrees with the people who marked its drafts (runs/judge_calibration.json). */
export const anAgreement = (agreement: Partial<Agreement> = {}): Agreement => ({
  status: 'uncalibrated',
  reason: 'Too few labels.',
  labelled_drafts: 1,
  overall_agreement: 0.75,
  criteria: [{ id: 'facts_cited', catch_rate: 0.5, pass_rate: 1, kappa: 0.2, agreement: 0.75, fail_labels: 1, pass_labels: 1 }],
  ...agreement,
})

/**
 * What the server sends as `judge.labels` (app/backend/desk/sources/marks.py): the latest mark a person gave each draft and question, and what the last
 * calibration measured. The agreement is null before there has been a calibration.
 */
export const aLabels = (labels: Partial<Labels> = {}): Labels => ({
  marks: [{ draft: 'Broker.md', day: 'practice', criterion: 'facts_cited', label: 'fail', by: 'Ana Ruiz', at: '2026-11-04T08:05:00Z', note: 'Wrong owner.' }],
  agreement: anAgreement(),
  ...labels,
})

/** The judge's answer with the marks people gave it. */
export const aJudgeLabelled = (labels: Labels = aLabels()): Judge => aJudge({ labels })

/** One day under inputs/: by default the practice morning, which ran, has an answer key and was scored on one line. */
export const aCase = (evalCase: Partial<Evals['cases'][number]> = {}): Evals['cases'][number] => ({
  day: 'practice',
  about: "The workshop's morning",
  has_run: true,
  at: '07:45',
  has_answer_key: true,
  score_lines: [{ label: 'Findings with the right state', got: 4, of: 5 }],
  item_counts: { completed: 46, missing_evidence: 13, known_explanation: 2, discrepancy: 8, not_applicable: 5, not_yet_due: 8 },
  ...evalCase,
})

/** Every day under inputs/ the practice morning, a day not run yet and a day with no answer key. */
const CASES: Evals['cases'] = [
  aCase(),
  aCase({ day: 'best_case', about: 'A clean morning', has_run: false, at: null, score_lines: null, item_counts: {} }),
  aCase({ day: 'held_out', about: 'A day nobody has tuned against', at: null, has_answer_key: false, score_lines: null, item_counts: {} }),
]

/** What the server answers for a day that was scored and path-checked, with the number check passed and nobody labelled. */
export const anEvals = (evals: Partial<Evals> = {}): Evals => ({
  day: 'practice',
  has_answer_key: true,
  score: aScore(),
  path: aPath(),
  judge: aJudge(),
  number_check: { status: 'pass', sentence: 'Every number in the findings is in its source row.', failures: [] },
  cases: CASES,
  problems: [],
  ...evals,
})
