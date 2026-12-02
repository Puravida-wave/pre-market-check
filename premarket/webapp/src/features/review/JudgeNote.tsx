import type { Draft, DraftMarks, Judge } from '../../api/types'
import { Notice } from '../../components/ui'
import { isCalibrated, problemsOf, questionOf, sameText, votesText } from '../../lib/judge'

/**
 * What the AI judge marked on this draft, from the marks it keeps beside the draft. It only advises: it blocks nothing, and the buttons do not change.
 * Its marks count for this exact text, so a draft that changed since is not read against them. A draft it has not marked says so.
 */
export function JudgeNote({ marks, judge, draft }: { marks: DraftMarks | null; judge: Judge | null; draft: Draft }) {
  if (!marks) return <p className="small muted">The judge has not marked this draft.</p>
  const problems = marks.status === 'graded' ? problemsOf(marks) : []
  const hint = judge && isCalibrated(judge.calibration) ? null : <p className="small muted">Not calibrated, so treat this as a hint.</p>

  if (!sameText(marks.sha256, draft.sha256)) return <Notice icon="spark">The judge marked an earlier version of this draft.</Notice>
  if (problems.length) {
    return (
      <Notice icon="spark">
        <b>The judge flagged:</b>
        <ul className="plain-list">
          {problems.map((r) => (
            <li key={r.id}>
              <b>{questionOf(judge, r.id)}</b> {r.reason || 'The judge gave no reason.'}
              {r.verdict === 'split' && <span className="muted"> The runs did not agree ({votesText(r)}).</span>}
            </li>
          ))}
        </ul>
        {hint}
      </Notice>
    )
  }
  if (marks.status === 'graded' && marks.passed_all && marks.results.length) return <Notice icon="spark"><b>The judge found no problems</b>{hint}</Notice>
  return <Notice icon="spark">The judge could not mark this draft.</Notice>
}
