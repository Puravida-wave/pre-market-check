import { otherTime } from '../shared'
import type { Facts } from '../types'
import { alertsVisual } from './alerts'
import { dayVisual } from './day'
import { runsVisual } from './handover'
import { instructionsVisual } from './instructions'
import { layersVisual } from './layers'
import { londonVisual } from './london'
import { ratioVisual } from './ratio'
import { changeVisual, scoreVisual } from './score'
import type { Visual } from './types'

export type { Visual } from './types'

/** The one evidence picture of a chapter, built live from the facts the screen holds. Null while the data is not there yet. */
export function visualFor(chapter: number, task: number, facts: Facts): Visual | null {
  if (chapter >= 1 && chapter <= 6 && otherTime(facts)) return null   // the picture of a run judged at another time is not the morning's
  switch (chapter) {
    case 1: return alertsVisual(facts.run)
    case 2: return dayVisual(facts.run, facts.clock ?? facts.taskClock)
    case 3: return ratioVisual(facts.run, facts.settings)
    case 4: return instructionsVisual(facts.run)
    case 5: return task === 4 ? null : layersVisual(facts.activity)
    case 6: return londonVisual(facts.run, facts.desk?.roles)
    case 7: return task === 4 ? changeVisual(facts) : scoreVisual(facts.run, facts.answerKey)
    case 8: return runsVisual(facts)
    default: return null
  }
}
