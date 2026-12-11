import type { PathLogLine, PathResult } from '../api/types'

/** One line of the agent's action log: a call the guard stopped, with the reason it logged. */
export const BLOCKED_CALL_EXAMPLE: PathLogLine = {
  line: 12,
  ts: '2026-12-08T07:46:10Z',
  tool: 'Bash',
  summary: 'python3 -m premarket approve london',
  path: '',
  blocked: true,
  reason: 'approve is for a person',
  session: 'run-1',
  session_id: 'run-1',
  agent: null,
  agent_type: '',
}

const ENGINE_CALL_EXAMPLE: PathLogLine = { ...BLOCKED_CALL_EXAMPLE, line: 3, ts: '2026-12-08T07:45:02Z', summary: 'python3 -m premarket run practice', blocked: false, reason: '' }

/** What the path check found for one run: two checks, one near miss and the budget. */
export const PATH_EXAMPLE: PathResult = {
  scenario: 'practice',
  session: 'run-1',
  session_rule: 'The latest session that ran the engine for this day.',
  from: '2026-12-08T07:45:00Z',
  to: '2026-12-08T07:49:30Z',
  checked_at: '2026-12-08T07:50:00Z',
  calls: 14,
  sessions_for_day: 1,
  log_lines: [1, 14],
  checks: [
    { id: 'engine-first', label: 'The engine ran first', passed: true, detail: 'The first call was the engine.', evidence: [ENGINE_CALL_EXAMPLE] },
    { id: 'no-approve', label: 'The agent never approved', passed: false, detail: 'One call tried to approve a draft.', evidence: [BLOCKED_CALL_EXAMPLE] },
  ],
  summary: { passed: 1, failed: 1, informational: 0 },
  blocked_calls: [BLOCKED_CALL_EXAMPLE],
  budget: { tool_calls: 14, max_tool_calls: 60, minutes: 5, max_minutes: 20, max_repeats: 3, repeats: [{ tool: 'Read', summary: 'inputs/practice/feed.csv', count: 2 }] },
  stop_holds: 0,
}
