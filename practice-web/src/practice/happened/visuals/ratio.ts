import type { CheckItem, RunState, Setting } from '../../../shared/api/types'
import { BORROW_LIMIT_SETTING } from '../../chapters/content'
import { settingNamed } from '../chapter2'
import { itemShowsLimit } from '../chapter3'
import { CHECK, itemOf, itemsOf, rowOf, subjectOf } from '../evidence'
import { figures, ratioOf, stateChip } from '../shared'
import type { RatioRow, RatioVisual } from './types'

/** The sum, in code, for one broker: `ratio = approved / requested = 61200000 / 76500000 = 0.80`. */
function sumOf(item: CheckItem | undefined): string | null {
  const ratio = item ? ratioOf(item) : null
  const { asked, approved } = item ? figures(item) : { asked: null, approved: null }
  return ratio === null ? null : `ratio = approved / requested = ${approved} / ${asked} = ${ratio.toFixed(2)}`
}

const rowOfItem = (item: CheckItem): RatioRow => {
  const chip = stateChip(item.state)
  return { bank: subjectOf(item), line: rowOf(item, 'borrow_check.csv')?.line ?? 0, ratio: ratioOf(item), chip, tone: chip.tone }
}

/** One bar for each broker, with the desk's limit drawn across them when a person has set it. */
export function ratioVisual(run: RunState | null, settings: Setting[] | null): RatioVisual | null {
  const items = itemsOf(run, CHECK.borrow)
  if (!run?.run || !items.length) return null
  const set = settingNamed(settings, BORROW_LIMIT_SETTING)
  const limit = set && set.value !== null ? { value: set.value, setBy: set.set_by } : null
  const jpm = itemOf(run, `${CHECK.borrow}:J.P. Morgan`)
  const applied = limit !== null && itemShowsLimit(jpm, limit.value)
  const rows = items.map(rowOfItem)
  const note = limit === null ? 'No limit is set yet, so no line is drawn. Set it in the first task.' : applied ? null : 'The borrow check does not use this limit yet. Build the rule, then run the check again.'
  const worked = rows.filter((r) => r.ratio !== null).map((r) => `${r.bank} ${r.ratio!.toFixed(2)}`).join(', ')
  const blank = rows.filter((r) => r.ratio === null).map((r) => r.bank)
  const summary = `Approved divided by requested: ${worked}.${blank.length ? ` ${blank.join(' and ')} has no answer yet, so no ratio is worked out.` : ''} ${limit ? `The limit is ${limit.value.toFixed(2)}, set by ${limit.setBy}.` : 'No limit is set, so no limit line is drawn.'}`
  return {
    kind: 'ratio',
    rows,
    limit,
    applied,
    sum: sumOf(jpm),
    limitText: limit ? `${BORROW_LIMIT_SETTING}: ${limit.value} · set by ${limit.setBy}` : `${BORROW_LIMIT_SETTING}: not set`,
    note,
    summary,
  }
}
