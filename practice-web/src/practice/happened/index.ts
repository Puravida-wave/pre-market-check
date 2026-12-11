import { allEarned } from '../progress/built'
import { checkedResult, deskResult, sentResult } from './chapter0'
import { alertsResult } from './chapter1'
import { loadedResult, ubsResult } from './chapter2'
import { limitResult, sortedResult } from './chapter3'
import { flagsResult, helperBriefResult, helpersResult } from './chapter4'
import { answersResult, blocksResult } from './chapter5'
import { decisionResult, londonResult, numberCheckResult } from './chapter6'
import { changedResult, judgeResult, pathResult, scoreResult } from './chapter7'
import { handoverResult, scheduleResult } from './chapter8'
import { agentOf, otherTime } from './shared'
import { attemptResult, endedEarly, finishedResult, hasFinished, orAttempt, stageWords, working } from './progress'
import type { Facts, Happened } from './types'

export { isTodo, textOf } from './types'
export type { Facts, Happened, ItemCard, Result } from './types'

/** The tasks of the morning, at the morning's clock, that read the run. A run judged at another time, such as 14:15, is not what they show. */
const READS_THE_MORNING = new Set(['1.1', '1.2', '2.1', '2.2', '2.3', '3.3', '4.3', '6.1', '6.2'])

/** What happened for one task of a chapter, built from the facts the app holds. Nothing in it is written by hand. */
export function happenedFor(chapter: number, task: number, facts: Facts): Happened {
  const key = `${chapter}.${task}`
  const later = READS_THE_MORNING.has(key) ? otherTime(facts) : null
  if (later) return { todo: `This run was judged at ${later}. Press Run to see the morning at ${facts.clock}.` }
  switch (key) {
    case '0.1': return { todo: 'Nothing to show for this one. Open the folder and a terminal, then go on.' }
    case '0.2': return { todo: 'The status above follows Claude Code. When it says ready, go on.' }
    case '0.3': return checkedResult(facts.ready)
    case '0.4': return sentResult(facts.ready)
    case '0.5': return deskResult(facts.desk)
    case '1.1': case '1.2': return alertsResult(facts.run)
    case '2.1': return loadedResult(facts.run)
    case '2.2': case '2.3': return ubsResult(facts.run, facts.settings, facts.clock)
    case '3.1': case '3.2': return limitResult(facts.settings)
    case '3.3': return sortedResult(facts.run, facts.settings)
    // The saved run, once loaded, is the result, whatever became of the agents' own last attempt.
    case '1.3': return working(facts) ?? (agentOf(facts)?.saved && hasFinished(facts) ? finishedResult(facts) : null) ?? attemptResult(facts) ?? (hasFinished(facts) ? finishedResult(facts) : { todo: 'Press Start to begin the full run.' })
    case '4.1': return helperBriefResult(facts.helpers)
    case '4.2': return helpersResult(facts.helpers)
    case '4.3': return flagsResult(facts.run, endedEarly(facts), stageWords(facts))
    case '5.1': case '5.2': case '5.3': return blocksResult(facts.activity)
    case '5.4': return answersResult(facts)
    case '6.1': return orAttempt(facts, londonResult(facts, working(facts)))
    case '6.2': return numberCheckResult(facts.run)
    case '6.3': return judgeResult(facts.run)
    case '6.4': return orAttempt(facts, decisionResult(facts.run, facts.desk?.roles))
    case '7.1': return scoreResult(facts.run, facts.answerKey !== null)
    case '7.2': return pathResult(facts.run)
    case '7.3': return judgeResult(facts.run)
    case '7.4': return changedResult(facts)
    case '8.1': return scheduleResult(facts.schedule, facts.card)
    case '8.2': return handoverResult(facts, allEarned(facts))
    default: return { todo: 'Nothing to show here yet.' }
  }
}
