import type { Judge, JudgeCalibration, JudgeDraft, JudgeGrade } from '../api/types'

export const VERDICT_LABEL: Record<JudgeGrade['verdict'], string> = { pass: 'Pass', fail: 'Fail', split: 'Split' }

/** How the runs voted, when they did not all agree: "2 of 3" on the side that won, or the two counts when none won. */
export function votesText(g: JudgeGrade): string {
  if (g.unanimous && g.verdict !== 'split') return ''
  if (g.verdict === 'split') return `${g.votes.pass} pass, ${g.votes.fail} fail`
  return `${g.votes[g.verdict]} of ${g.votes.pass + g.votes.fail}`
}

/** The question a mark answers, from the judge's own list. Without the list, the question's name in plain letters. */
export const questionOf = (judge: Judge | null, id: string): string => judge?.criteria.find((c) => c.id === id)?.question || id.replace(/_/g, ' ')

/** A draft that has grades to show. One that could not be graded is listed apart and never counted as a fail. */
export const isGraded = (d: JudgeDraft): boolean => d.status === 'graded' && d.results.length > 0

/** The questions a draft did not clearly pass: the ones it failed and the ones the runs could not agree on. */
export const problemsOf = (d: Pick<JudgeDraft, 'results'>): JudgeGrade[] => d.results.filter((r) => r.verdict !== 'pass')

/** The judge's grades are of this exact text only when the fingerprints match. */
export const sameText = (judged: string, current: string): boolean => judged !== '' && judged === current

export const percent = (fraction: number): string => `${Math.round(fraction * 100)}%`

export const isCalibrated = (c: JudgeCalibration | null): boolean => c?.status === 'calibrated'
