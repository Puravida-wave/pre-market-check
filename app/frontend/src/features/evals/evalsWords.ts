import { formatUtc } from '@shared/lib/format'
import { isStateId, STATE_LABEL } from '@shared/lib/states'
import { couldNotRead } from '../../lib/problems'
import type { Evals } from './queries'

type ScoreLine = NonNullable<Evals['score']>['lines'][number]
type EvalCase = Evals['cases'][number]
type NumberCheck = Evals['number_check']

/**
 * The sentence the screen starts with: whether the day was scored. A day with no answer key cannot be. A score the server could not read is not "not
 * scored yet".
 */
export function evalsSentence({ score, has_answer_key, problems }: Evals): string {
  if (score === null && couldNotRead('score', problems)) return 'The score could not be read, so it is not known whether this day was scored.'
  if (score === null) return has_answer_key ? 'Not scored yet.' : 'Not scored yet, and this day has no answer key to score it against.'
  return `This day was scored at ${formatUtc(score.at)}.`
}

/** One line of a score, as the scorer counted it: "Findings 5 of 6". Lines are never blended into one number. */
export const scoreLineWords = (line: ScoreLine): string => `${line.label} ${line.got} of ${line.of}`

/** What a score of an earlier run says first, before the server's sentence says which run: the score is not of the run on record. */
export const SCORE_OF_AN_EARLIER_RUN = 'This score is of an earlier run.'

/** The number check's status in words, as the one sentence of it uses them. */
export const NUMBER_CHECK_WORDS: Record<Exclude<NumberCheck['status'], 'none'>, string> = {
  pass: 'passed',
  fail: 'failed',
  out_of_date: 'out of date',
}

/** Whether a case ran, and the time of day it judged the day at when its record says (`at` is a time of day, "07:45"). */
export function ranWords(evalCase: EvalCase): string {
  if (!evalCase.has_run) return 'Not yet'
  return evalCase.at === null ? 'Yes' : `Yes, judged at ${evalCase.at}`
}

/** The items of a case by state, as the server counted them, or that it counted none (a day that has not run has none to count). */
export function itemsWords({ item_counts }: EvalCase): string {
  const counted = Object.entries(item_counts)
  if (counted.length === 0) return 'Not counted'
  return counted.map(([state, count]) => `${count} ${isStateId(state) ? STATE_LABEL[state] : state}`).join(', ')
}

/** A case's score, line by line, or that it was not scored. */
export const caseScoreWords = ({ score_lines }: EvalCase): string => (score_lines === null ? 'Not scored yet' : score_lines.map(scoreLineWords).join(' · '))
