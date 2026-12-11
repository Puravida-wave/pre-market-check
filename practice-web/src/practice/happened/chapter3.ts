import type { CheckItem, RunState, Setting } from '../../shared/api/types'
import { BORROW_LIMIT_SETTING } from '../chapters/content'
import { atStory } from '../../shared/lib/format'
import { CHECK, itemOf } from './evidence'
import { brokerCard, settingNamed } from './chapter2'
import { ATTENTION, GOOD, QUIET, cardOfItem, ratioOf, stateChip } from './shared'
import type { Happened } from './types'

/** The limit as a person reads it: two decimals. */
const shown = (value: number): string => value.toFixed(2)

/** After the form: the limit, who set it and when, in the time of the story the server gives it, and the file it lives in. */
export function limitResult(settings: Setting[] | null): Happened {
  const limit = settingNamed(settings, BORROW_LIMIT_SETTING)
  if (!limit || limit.value === null) return { todo: 'Set the limit first.' }
  const section = limit.key.split('.')[0] ?? ''
  const why = limit.why ? ` Why: ${limit.why}` : ''
  return {
    chip: GOOD('Saved'),
    headline: 'Your limit is saved',
    cards: [{ key: limit.key, chip: GOOD('Saved'), title: 'Borrow approval limit', text: `${shown(limit.value)}, set by ${limit.set_by}${atStory(limit.story_at)}.${why}`, cite: { text: `${limit.file} · ${section}` } }],
    notes: [],
  }
}

/** The borrow check applies the limit when its own words about the rule carry that number. */
export function itemShowsLimit(item: CheckItem | undefined, limit: number): boolean {
  // A limit that is set but not compared yet says so in the check's own note, and its words still carry the number.
  if (/does not compare/i.test(item?.notes ?? '')) return false
  const words = `${item?.expected ?? ''} ${item?.notes ?? ''}`
  return (words.match(/\d*\.\d+|\d+/g) ?? []).some((n) => Math.abs(Number(n) - limit) < 1e-9)
}

/** The room tries a lower limit: five points under J.P. Morgan's share, so it passes. */
const lowerLimit = (ratio: number): number => Math.round((ratio - 0.05) * 100) / 100

/** After the run: where J.P. Morgan stands against the limit the room set, and UBS's blank. */
export function sortedResult(run: RunState | null, settings: Setting[] | null): Happened {
  const limit = settingNamed(settings, BORROW_LIMIT_SETTING)?.value ?? null
  const jpm = itemOf(run, `${CHECK.borrow}:J.P. Morgan`)
  if (limit === null) return { todo: 'Set the limit first.' }
  if (!run?.run || !jpm) return { todo: 'Press Run the check again first.' }
  const ratio = ratioOf(jpm)
  const ubs = itemOf(run, `${CHECK.borrow}:UBS`)
  const gs = itemOf(run, `${CHECK.borrow}:Goldman Sachs`)
  const gsRatio = gs ? ratioOf(gs) : null
  // Goldman Sachs was approved in part too: within the limit it is completed, and the card says so.
  const gsCard = gs ? [cardOfItem(gs, `${gsRatio === null ? 'No share' : shown(gsRatio)} against ${shown(limit)}.${gs.state === 'completed' ? ' Within your limit.' : ''}`, 'borrow_check.csv')] : []
  const ubsCard = ubs ? [ubs.state === 'missing_evidence' ? cardOfItem(ubs, 'Still no answer. A blank is never divided.', 'borrow_check.csv') : brokerCard(ubs)] : []
  if (!itemShowsLimit(jpm, limit)) {
    return {
      chip: QUIET('Waiting for you'),
      headline: 'The check does not use your limit yet',
      cards: [cardOfItem(jpm, `${ratio === null ? 'No share' : shown(ratio)}. Your limit of ${shown(limit)} is not in the borrow check yet.`, 'borrow_check.csv'), ...(gs ? [brokerCard(gs)] : []), ...ubsCard],
      notes: [{ label: 'NOTE', text: 'Build the rule with Claude Code first, then run the check again.' }],
    }
  }
  const below = jpm.state === 'discrepancy'
  const text = `${ratio === null ? 'No share' : shown(ratio)} against ${shown(limit)}. Code worked it out, not the AI.`
  return {
    chip: below ? ATTENTION(stateChip(jpm.state).label) : stateChip(jpm.state),
    headline: below ? 'J.P. Morgan approved below your limit' : 'J.P. Morgan is within your limit',
    cards: [cardOfItem(jpm, text, 'borrow_check.csv'), ...gsCard, ...ubsCard],
    notes: below && ratio !== null && ratio > 0.05 ? [{ label: 'TRY', text: `Set the limit to ${shown(lowerLimit(ratio))} and run again: J.P. Morgan passes. The number lives in your settings.` }] : [],
    inPlace: 'every sum is done in code, against a limit a person set.',
  }
}
