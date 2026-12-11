// What GET /controls answers, built for the tests of Settings and of the run strip, key for key as the server sends it. The values are those of the
// practice morning's recorded answers (contract/real/*.controls.json), with a person and a run on record so that every part has something to say.
import type { Controls } from '../api/controls'
import { ANA, BEN, ROLES, TOM } from './meta'

type Wall = NonNullable<Controls['harness']>[number]

const HARNESS: Wall[] = [
  {
    part: 'hook_wired',
    holds: 'Every call of the agents is judged before it runs.',
    held_by: ['hook'],
    ok: true,
    sentence: 'The guard hook is wired and refused a test call.',
  },
  { part: 'stop_check', holds: 'A run does not end with a finding unfinished.', held_by: ['hook'], ok: true, sentence: 'The stop check is wired.' },
  {
    part: 'deny_rules',
    holds: 'The answer keys and the settings cannot be read or written.',
    held_by: ['rule'],
    ok: true,
    sentence: 'The deny rules are in the settings.',
  },
  { part: 'connectors', holds: 'No connector (MCP) is allowed.', held_by: ['hook', 'rule', 'setting'], ok: true, sentence: 'No connector is allowed.' },
]

/** The harness with the walls named down: each says what is wrong in the server's own sentence. */
export const wallsDown = (...parts: string[]): Wall[] => HARNESS.map((wall) => (
  parts.includes(wall.part) ? { ...wall, ok: false, sentence: `The server says the ${wall.part.replace(/_/g, ' ')} is not wired.` } : wall
))

/** The limits the desk owns: one with a value that a person set, one nobody has set. */
export const LIMITS: NonNullable<Controls['limits']> = [
  {
    key: 'borrow.min_approval_ratio',
    label: 'Lowest share of a borrow request you accept',
    value: 0.85,
    set_by: 'Ana Ruiz',
    set_at: '2026-12-01T21:36:56Z',
    story_at: '07:46',
    why: "The room's number",
    file: 'config/thresholds.json',
  },
  {
    key: 'recheck.borrow_broker_side',
    label: 'Check a broker again after',
    value: null,
    unit: 'minutes',
    set_by: '',
    set_at: '',
    why: '',
    file: 'config/routing.json',
  },
]

/** What PUT /settings answers once a person set the first limit: the limit as GET /controls will now show it, under the name it was set by. */
export const aSetLimit = (limit: Partial<NonNullable<Controls['limits']>[number]> = {}): NonNullable<Controls['limits']>[number] => ({
  key: 'borrow.min_approval_ratio',
  label: 'Lowest share of a borrow request you accept',
  value: 0.9,
  set_by: 'Ana Ruiz',
  set_at: '2026-12-02T08:00:00Z',
  story_at: '07:50',
  why: 'The room agreed',
  file: 'config/thresholds.json',
  ...limit,
})

/** The first sentence of Settings when nothing is down and nothing could not be read. */
export const SETTINGS_LEAD = 'The agents draft and never act, and a person sets the limits: 2 actions are locked against them.'

/** The controls of the practice morning: two runs on record, every wall holding, nothing unread. */
const PRACTICE: Controls = {
  limits: LIMITS,
  alert_levels: ['Critical', 'Error'],
  blocking: {
    markets: [{ mic: 'XLON', name: 'London', also: [] }, { mic: 'XNAS', name: 'New York', also: ['XNYS'] }],
    blocks: { '5': 'an alert nobody has acknowledged' },
    exceptions: { '1': 'a close price that is missing or does not agree' },
  },
  owners: [{ route: 'borrow_broker_side', owner: 'Broker' }, { route: 'market_access', owner: 'ATI' }],
  roles: ROLES,
  people: [ANA, TOM, BEN],
  locked_actions: [
    { action: 'Set a limit', hook: 'The limits belong to the desk. A person sets them with ./pm set.', deny: 'Bash(python3 -m premarket set *)' },
    { action: 'Acknowledge an alert', hook: 'Acknowledging an alert belongs to a person.', deny: 'None: the guard alone holds it.' },
  ],
  agent_stage: { enabled: true, reason: null },
  run_limits: { model: 'claude-opus-5-5', max_turns: 100, max_minutes: 30, max_budget_usd: '$10.00' },
  schedule: {
    is_example: true,
    timezone: 'UTC',
    jobs: [{ name: 'morning', at: '07:00', steps: ['run'] }],
    next: [{ job: 'morning', at: '2026-12-02T07:00:00Z', local: 'Wed 2 Dec 07:00 UTC' }],
    last: [],
  },
  schedule_problem: null,
  job_card: { owner: 'Ana Ruiz', deputy: '', ready_by: '07:30', if_late: 'Call the owner' },
  harness: HARNESS,
  agents: [
    {
      name: 'premarket-run',
      does: 'The Chief. Reads what the checks flagged and writes the findings.',
      model: 'claude-opus-5-5',
      tools: 'Read, Grep, Glob, Bash, Write, Agent',
    },
    { name: 'systems-connectivity', does: 'Alerts, feeds, engines, market hours.', model: 'claude-sonnet-5-5', tools: 'Read, Grep, Glob' },
  ],
  spend: {
    budget_per_run_usd: '$10.00',
    runs: 2,
    last: { at: '2026-12-01T21:38:30Z', cost_usd: '$2.33', turns: 41, minutes: 12, outcome: 'done' },
    total_usd: '$3.40',
    usage: { state: 'alive', sentence: 'The agent ran in the last week.' },
  },
  handover: { written: true, at: '2026-12-01T22:30:00Z', path: 'runs/handover.md' },
  has_answer_key: true,
  problems: [],
}

/** The controls of the practice morning, with the parts a test names changed. */
export const aControls = (controls: Partial<Controls> = {}): Controls => ({ ...PRACTICE, ...controls })
