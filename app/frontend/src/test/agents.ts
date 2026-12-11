import type { AgentCheck, AgentHook, Agents, TeamAgent } from '../api/agents'

// What GET /agents answers, key for key as the server sends it (the recorded answers of the real server hold the same keys). Nothing here ships.

const LAST_AT = '2026-12-01T21:50:00Z'

/** An agent that has made no call in the run: a patch gives what it did. */
const idle = (agent: Pick<TeamAgent, 'name' | 'role' | 'stream' | 'checks' | 'does' | 'model' | 'tools' | 'skills'>): TeamAgent => (
  { ...agent, judging: null, state: 'not used', handed: 0, calls: 0, refused: 0, last: null }
)

/** The tools of an agent are one text: the names in the order of its card, or `none`. */
const READ_ONLY = 'Read, Grep, Glob'

/** A check of the engine, as the evidence sheet names it. */
const check = (id: string, name: string): AgentCheck => ({ id, name })

const CHIEF: TeamAgent = {
  name: 'premarket-run',
  role: 'lead',
  stream: null,
  checks: [],
  does: 'The Chief. Runs the pre-market workflow for one scenario from step 7 to step 11, then stops for a person.',
  model: 'claude-opus-5-5',
  tools: 'Bash(python3 -m premarket *), Edit(/runs/**), Agent, Skill, Read(/**)',
  skills: ['premarket-run', 'alerts-triage', 'borrow-followup', 'escalation-draft'],
  judging: null,
  state: 'done',
  handed: null,
  calls: 41,
  refused: 1,
  last: { at: LAST_AT, text: 'ran python3 -m premarket cite practice', blocked: false },
}

const SYSTEMS: TeamAgent = {
  ...idle({
    name: 'systems-connectivity',
    role: 'helper',
    stream: 'systems-connectivity',
    checks: [check('0', 'Trading hours and applicability'), check('4', 'Order books'), check('5', 'Admiral alerts'), check('7', 'Tyburn health')],
    does: 'Read-only investigator for items on trading hours, order books, alerts and feed health.',
    model: 'claude-sonnet-5-5',
    tools: READ_ONLY,
    skills: ['alerts-triage'],
  }),
  state: 'done',
  handed: 3,
  calls: 12,
  last: { at: '2026-12-01T21:47:30Z', text: 'read inputs/practice/alerts_check.csv', blocked: false },
}

const PRICES: TeamAgent = {
  ...idle({
    name: 'prices-positions',
    role: 'helper',
    stream: 'prices-positions',
    checks: [check('1', 'Close prices'), check('2', 'Positions'), check('2b', 'Suggested manual trades'), check('3', 'Borrow')],
    does: 'Read-only investigator for items on close prices, positions, manual trades and borrow.',
    model: 'claude-sonnet-5-5',
    tools: READ_ONLY,
    skills: ['borrow-followup', 'position-break'],
  }),
  state: 'done',
  handed: 2,
  calls: 9,
  last: { at: '2026-12-01T21:48:10Z', text: 'read inputs/practice/positions.csv', blocked: false },
}

const RISK = idle({
  name: 'risk-changes',
  role: 'helper',
  stream: 'risk-changes',
  checks: [check('6', 'Risk settings'), check('6b', 'Risk instructions'), check('8', 'Tyburn signals and features')],
  does: 'Read-only investigator for items on risk settings, risk instructions and signals.',
  model: 'claude-sonnet-5-5',
  tools: READ_ONLY,
  skills: ['risk-instruction-trace'],
})

const FORECASTS = idle({
  name: 'forecasts-alphas',
  role: 'helper',
  stream: 'forecasts-alphas',
  checks: [check('9', 'Alpha strength'), check('12', 'Desires and forecasts'), check('13', 'Alpha status')],
  does: 'Read-only investigator for items on alpha strength, desires and forecasts.',
  model: 'claude-sonnet-5-5',
  tools: READ_ONLY,
  skills: ['forecast-staleness'],
})

/** The questions of the rubric the judge answers of each draft, as the server lists them. */
export const QUESTIONS = [
  { id: 'subject_actionable', question: 'Can the owner tell from the subject alone what is wrong and with whom?' },
  { id: 'facts_cited', question: "Does every statement under 'What we found' carry a file:line reference?" },
  { id: 'clear_ask', question: "Does 'What we need from you' ask for specific actions the owner can take?" },
]

/** The judge is never started by the App or the agents: its calls, refusals and hand-overs are null, and its skills an empty list. */
const JUDGE: TeamAgent = {
  name: 'judge',
  role: 'judge',
  stream: null,
  checks: [],
  does: 'Marks drafts in the evals only.',
  model: 'claude-opus-5-5',
  tools: 'none',
  skills: [],
  judging: { votes: 3, questions: QUESTIONS },
  state: 'not run',
  handed: null,
  calls: null,
  refused: null,
  last: null,
}

/** The team as the server lists it: the lead, the four helpers in the order the agent stage has them, the judge. */
export const TEAM: TeamAgent[] = [CHIEF, SYSTEMS, PRICES, RISK, FORECASTS, JUDGE]

/** The hooks the settings wire, as the server lists them: the guard, the quality check after edits and at the end of a helper or the lead, the stop check. */
export const HOOKS: AgentHook[] = [
  { event: 'PreToolUse', matcher: '*', file: 'guard.py', timeout: null, walls: ['hook_wired', 'hook_refuses'] },
  { event: 'PostToolUse', matcher: 'Edit|Write|MultiEdit|NotebookEdit', file: 'quality.py', timeout: 30, walls: [] },
  { event: 'Stop', matcher: null, file: 'stop.py', timeout: null, walls: ['stop_check'] },
  { event: 'Stop', matcher: null, file: 'quality.py', timeout: 120, walls: [] },
  { event: 'SubagentStop', matcher: null, file: 'quality.py', timeout: 120, walls: [] },
]

/** The day's latest run of the agents, ended: the answer when the page is opened after it. */
export function anAgents(patch: Partial<Agents> = {}): Agents {
  return {
    day: 'practice',
    sentence: 'The Chief and 2 of the 4 helpers worked: 62 calls, 1 refused by the guard.',
    running: false,
    run: { mode: 'run', started_at: '2026-12-01T21:40:00Z', finished_at: '2026-12-01T21:52:00Z', outcome: 'done' },
    agents: TEAM,
    hooks: HOOKS,
    problems: [],
    ...patch,
  }
}

/** The team with one agent changed: the one of this name takes the patch, every other stays as it is. */
export const teamWith = (name: string, patch: Partial<TeamAgent>): TeamAgent[] => TEAM.map((one) => (one.name === name ? { ...one, ...patch } : one))

/** The team while a run works: the lead has made this many calls, and the sentence is the server's. */
export const anAgentsAtWork = (calls: number): Agents => anAgents({
  running: true,
  sentence: `The Chief is working: ${calls} calls so far, 0 refused by the guard.`,
  run: { mode: 'run', started_at: '2026-12-01T21:40:00Z', finished_at: null, outcome: null },
  agents: teamWith('premarket-run', { state: 'working', calls, refused: 0 }),
})
