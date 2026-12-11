import type { ClaudeQuestions, LineRan, Terminal } from '../types'

// What GET and POST /terminal answer, key for key as the server sends them (the recorded answers of the real server hold the same keys). Nothing here ships.

export const AVAILABLE: ClaudeQuestions = { available: true, sentence: null, model: 'claude-opus-5-5', max_budget_usd: '$10.00' }

/** The Terminal as the server describes it: two lines the guard lets through, one line typed earlier that ran and one that was refused. */
export const aTerminal = (patch: Partial<Terminal> = {}): Terminal => ({
  allowed: [
    { line: 'python3 -m premarket status practice', what: 'where the day stands' },
    { line: 'claude -p "<question>"', what: 'ask Claude a question about the day' },
  ],
  history: [
    { at: '2026-11-04T07:50:00Z', by: 'Ana Ruiz', line: 'python3 -m premarket status practice', allowed: true, sentence: null, exit: 0, seconds: 1 },
    {
      at: '2026-11-04T07:51:00Z',
      by: 'Tom Baker',
      line: 'python3 -m premarket approve practice',
      allowed: false,
      sentence: 'Approving is for a named person in the app.',
      exit: null,
      seconds: null,
    },
  ],
  claude: AVAILABLE,
  problems: [],
  ...patch,
})

/** What a line printed, as POST /terminal answers: it ran, ended with exit 0 after two seconds and was not cut. */
export const printed = (patch: Partial<LineRan> = {}): LineRan => ({
  ok: true,
  line: 'python3 -m premarket status practice',
  exit: 0,
  seconds: 2,
  output: 'Step 12 waits for a person.',
  truncated: false,
  cost_usd: null,
  process: 'p1',
  ...patch,
})

