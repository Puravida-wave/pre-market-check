import { plural } from '@shared/lib/format'
import type { AgentCheck, AgentHook, AgentRole, Judging } from '../api/agents'

/** What each kind of agent is called, in the owner's words: the lead, a helper subagent of it, and the judge, which stands apart from both. */
export const ROLE_LABEL: Record<AgentRole, string> = { lead: 'Lead agent', helper: 'Helper subagent', judge: 'Judge' }

/** What each kind of agent is, in the owner's words. The page's own, as the legend of the marks is: the server gives the roles, not their meaning. */
export const ROLE_MEANS: Record<AgentRole, string> = {
  lead: 'The main session that runs the skill premarket-run.',
  helper: 'One of the four in .claude/agents. Only the lead starts it, and it can only read.',
  judge: 'A separate agent, not a subagent of the lead: the settings refuse the lead the right to start it.',
}

/** A helper subagent's checks as one line: each check by its name, as the evidence sheet names it, in the server's order. */
export const checksWords = (checks: readonly AgentCheck[]): string => checks.map((check) => check.name).join(', ')

/** The id of a check and its name, as the panel lists them: "2b Suggested manual trades". */
export const checkWords = (check: AgentCheck): string => `${check.id} ${check.name}`

/** How many independent votes mark each draft, in words: "3 votes a draft". The majority stands. */
export const votesWords = (judging: Judging): string => `${plural(judging.votes, 'vote')} a draft`

/** When a hook runs, in words, for the events the settings use. An event the page has no words for is said as the server sent it. */
const WHEN: Record<string, string> = {
  PreToolUse: 'Before every call of the lead and of every helper',
  PostToolUse: 'After an edit',
  SubagentStop: 'When a helper ends',
  Stop: 'When the lead ends',
}
export const hookWhen = (hook: AgentHook): string => WHEN[hook.event] ?? `On ${hook.event}`

/** What a hook holds, in plain words, for the files the repo ships. A file the page has no words for says none: its name stands alone. */
const HOLDS: Record<string, string> = {
  'guard.py': 'Refuses a call the rules forbid, before it runs.',
  'stop.py': 'A run cannot end with findings nobody checked.',
  'quality.py': "Checks what was written against the desk's quality rules, and refuses to let an agent end while a check is red.",
}
export const hookHolds = (hook: AgentHook): string | null => (hook.file === null ? null : (HOLDS[hook.file] ?? null))

/** What the last run of the agents was, in words, for the two kinds the server tells apart. */
const RUN_MODE: Record<'run' | 'recheck', string> = { run: 'A run of the agents', recheck: 'A recheck: step 15 in code, then the lead agent on what changed' }
export const lastRunWords = (run: { mode: 'run' | 'recheck' } | null): string | null => (run === null ? null : RUN_MODE[run.mode])

/** What the Recheck button does to the fleet: it runs step 15, which is code, and then starts the lead agent on what changed (./pm recheck). */
export const RECHECK_WORDS = 'The Recheck button runs this step, which is code, and then starts the lead agent on what changed.'
