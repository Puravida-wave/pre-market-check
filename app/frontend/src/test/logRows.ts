import type { AgentRunRecord, LogRow, Logs } from '../api/logs'

/** What a row of the sample day says of itself: a test gives the parts it cares about, and the rest is a plain row of code. */
type Said = Partial<LogRow> & Pick<LogRow, 'n' | 'at' | 'text'>

/** A row of the timeline. A row carries no detail unless a test gives one: the server's `detail` is null when it can give none. */
export const aRow = (said: Said): LogRow => ({
  source: 'checks',
  kind: 'code',
  group: 'checks',
  blocked: false,
  who: 'Code',
  result: null,
  step: null,
  reference: null,
  detail: null,
  ref: null,
  ...said,
})

/** The practice morning as the server tells it: a read, a check, two steps of the AI (one blocked by the guard), a person's decision, and a job. */
export const MORNING: LogRow[] = [
  aRow({
    n: 1,
    at: '2026-11-04T07:45:02Z',
    group: 'reads',
    text: 'Read alerts_check.csv as of 07:45.',
    result: 'ok',
    step: { n: 3, name: 'Load inputs' },
    reference: 'alerts_check.csv',
    detail: {
      action: 'read a file',
      target: 'inputs/practice/alerts_check.csv',
      guard: 'allowed',
      receipt: 'sha256 ae8b1c18',
      used_in: 'Run checks',
      read: { file: 'inputs/practice/alerts_check.csv', line: 3, values: { alert_id: 'ENG-003', severity: 'Critical' } },
    },
  }),
  aRow({
    n: 2,
    at: '2026-11-04T07:46:10Z',
    text: 'Ran the 18 checks for practice, every market judged at 07:45.',
    result: 'discrepancy',
    step: { n: 4, name: 'Run checks' },
    reference: 'run-practice-1',
    detail: { action: 'ran the checks', target: 'practice', guard: 'allowed', receipt: 'run.json', used_in: 'The Board', read: null },
  }),
  aRow({
    n: 3,
    at: '2026-11-04T07:48:00Z',
    source: 'calls',
    kind: 'ai',
    group: 'ai',
    who: 'Chief',
    text: 'Handed ENG-003 to the systems helper.',
    detail: { action: 'ran a helper', target: 'ENG-003', guard: null, receipt: null, used_in: null, read: null },
  }),
  aRow({
    n: 4,
    at: '2026-11-04T07:49:30Z',
    source: 'calls',
    kind: 'ai',
    group: 'ai',
    blocked: true,
    who: 'Chief',
    text: 'Tried to approve the Platform Support draft, and the guard refused.',
    result: 'blocked',
    reference: 'call 4',
    detail: { action: 'approve a draft', target: 'Platform Support', guard: 'Only a named person approves.', receipt: null, used_in: null, read: null },
  }),
  aRow({
    n: 5,
    at: '2026-11-04T07:56:00Z',
    source: 'desk',
    kind: 'person',
    group: 'people',
    who: 'Ana Ruiz',
    text: 'Approved the draft to ATI.',
    result: 'ok',
    reference: 'draft-7',
  }),
  aRow({ n: 6, at: '2026-11-04T07:57:00Z', source: 'scheduler', group: null, text: 'The scheduler woke the recheck job.' }),
]

/** `count` rows of code, one a minute from 07:00, for a table of more than one page. */
export const manyRows = (count: number): LogRow[] => Array.from({ length: count }, (_, at) => aRow({
  n: at + 1,
  at: `2026-11-04T07:${String(at).padStart(2, '0')}:00Z`,
  text: `Step ${at + 1} of the long morning.`,
}))

/** One run of the agents, as the server records it when it ends. */
export const aRun = (run: Partial<AgentRunRecord> = {}): AgentRunRecord => ({
  day: 'practice',
  mode: 'run',
  started_at: '2026-12-01T21:36:00Z',
  finished_at: '2026-12-01T21:38:30Z',
  outcome: 'done',
  duration_s: 150,
  time_used: '2 min',
  time_allowed: '30 min',
  turns: 42,
  cost_usd: '$1.23',
  note: '',
  runtime: 'Claude Code',
  models: ['claude-opus-5-5', 'claude-sonnet-5-5'],
  claude_code_version: '2.1.340',
  session_id: 's1',
  settings_fingerprint: 'abc',
  limits: { max_turns: 100, max_minutes: 30, max_budget_usd: '$10.00' },
  ...run,
})

/** The answer of GET /logs: its `timeline` is what Logs shows, its `agent_runs` what Run shows. The parts no screen uses are held as plain as can be. */
export function aLogs(logs: Partial<Logs> = {}): Logs {
  return {
    calls: { events: [], read: 0, blocked: 0, truncated: false, bytes: 0, limit_bytes: 524288 },
    agent_runs: [aRun()],
    schedule: null,
    schedule_problem: null,
    desk: { events: [], truncated: false, full: false, bytes: 0, limit_bytes: 20971520 },
    timeline: [],
    problems: [],
    ...logs,
  }
}
