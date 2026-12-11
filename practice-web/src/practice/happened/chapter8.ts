import type { ActivityEvent, Schedule } from '../../shared/api/types'
import { cardOf } from './card'
import { GOOD, QUIET } from './shared'
import type { Facts, Happened, ItemCard } from './types'

/** A call that wrote the handover note: Claude ran `premarket handover`, or the page's own button did, which the engine's feed line says. */
const HANDOVER_COMMAND = /(?:\bpremarket|(?<![\w/])\.[/\\]pm)\s+handover\b/
export const wroteHandover = (e: ActivityEvent): boolean => !e.blocked && e.kind === 'command' && (e.source === 'engine' ? /^wrote the handover note\b/.test(e.text) : HANDOVER_COMMAND.test(e.text))

const filledLine = (parts: [string, string][]): string => parts.map(([label, value]) => `${label} ${value || 'not filled in'}`).join(', ')

/** The job card, read only: Set up started it with who built it and who owns it. The deadline and the deputy are the room's to fill in with Claude Code. */
function cardCard(card: Facts['card']): ItemCard {
  const { builtBy, owner, deputy, readyBy } = cardOf(card)
  const filled = Boolean(owner && deputy && readyBy)
  return {
    key: 'card', chip: filled ? GOOD('Filled') : QUIET('Started'), title: 'The job card',
    text: `${filledLine([['Built by', builtBy], ['Owner', owner], ['Deputy', deputy], ['Ready', readyBy]])}.${filled ? '' : ' Set up started it. The deadline and the deputy are yours to fill in.'}`, cite: { text: 'agent.json' },
  }
}

/** After the card and the handover: what the card says, what the run found, and what Engineering still adds. */
export function handoverResult(facts: Facts, allEarned: boolean): Happened {
  const findings = facts.run?.findings?.findings ?? []
  const found: ItemCard = findings.length
    ? { key: 'found', chip: GOOD(`${findings.length} ${findings.length === 1 ? 'issue' : 'issues'}`), title: 'What it found', text: `${findings.length} ${findings.length === 1 ? 'finding' : 'findings'}, ${findings.filter((f) => f.blocking).length} blocking.`, cite: { text: `runs/${facts.day}/findings.json` } }
    : { key: 'found', chip: QUIET('No run'), title: 'What it found', text: 'The full run has not finished yet.' }
  // A call of this exercise wrote the note, by Claude's command or by the button: the page is reading it, and shows it as soon as it has it.
  const written = facts.activity.some(wroteHandover)
  // What Engineering must add, step by step, is what the server wrote into the note: the note is read below, as it was written.
  const adds: ItemCard = facts.handover
    ? { key: 'adds', chip: GOOD('Written'), title: 'What Engineering adds', text: 'The note lists, step by step, what Engineering has to add before this runs by itself.', cite: { text: facts.handover.path } }
    : written
      ? { key: 'adds', chip: QUIET('Written'), title: 'What Engineering adds', text: 'The note is written. It appears below as soon as it is read.', cite: { text: 'runs/handover.md' } }
      : { key: 'adds', chip: QUIET('Not written'), title: 'What Engineering adds', text: 'Send the prompt above. The note lists, step by step, what Engineering has to add.' }
  const { owner, deputy } = cardOf(facts.card)
  return {
    chip: facts.handover ? GOOD('Ready') : written ? QUIET('Written') : QUIET('Waiting for you'),
    headline: facts.handover ? 'Your handover is ready for Engineering' : written ? 'Your handover is written' : 'Your handover is not written yet',
    cards: [cardCard(facts.card), found, adds],
    notes: [],
    inPlace: allEarned && owner && deputy ? 'All seven in place, with an owner and a deputy.' : undefined,
  }
}

/** After Set when it runs: each job and when it runs, and the job card. The next five runs are on the form. */
export function scheduleResult(schedule: Schedule | null, card: Facts['card']): Happened {
  if (!schedule?.jobs.length || schedule.is_example) {
    return { chip: QUIET('Waiting for you'), headline: 'No schedule is saved yet', cards: [cardCard(card)], notes: [{ label: 'NOTE', text: 'Set one time for each market in the form. Your name goes next to it.' }] }
  }
  return {
    chip: GOOD('Saved'),
    headline: 'The schedule is saved',
    cards: [...schedule.jobs.slice(0, 3).map((j) => ({ key: j.name, chip: GOOD('Saved'), title: j.name, text: `Runs at ${j.at}: ${j.steps.join(', ')}.`, cite: { text: 'config/schedule.json' } })), cardCard(card)],
    notes: [{ label: 'NOTE', text: 'Nothing runs until someone starts `./pm schedule start`.' }],
  }
}
