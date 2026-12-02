import { useId, useState } from 'react'
import type { Draft, Judge, JudgeCalibration, JudgeDraft, JudgeError, JudgeGrade } from '../../api/types'
import { Icon, type IconName } from '../../components/Icon'
import { Notice } from '../../components/ui'
import { num } from '../../lib/format'
import { VERDICT_LABEL, isGraded, percent, questionOf, sameText, votesText } from '../../lib/judge'

const VERDICT_ICON: Record<JudgeGrade['verdict'], IconName> = { pass: 'check-circle', fail: 'x-circle', split: 'circle-half' }

const labelled = (n: number) => `${n} ${n === 1 ? 'draft' : 'drafts'} labelled so far.`

/** How far the judge can be trusted. Until people have labelled enough drafts and it agrees with them, it is advisory only. */
function CalibrationLine({ cal }: { cal: JudgeCalibration | null }) {
  const agrees = cal?.overall_agreement == null ? null : percent(cal.overall_agreement)
  if (cal?.status === 'calibrated') {
    return (
      <Notice tone="ok">
        <b>{agrees ? `Agrees with people on ${agrees} of labelled grades.` : 'Calibrated.'}</b> {labelled(cal.labelled_drafts)}
      </Notice>
    )
  }
  if (cal?.status === 'below_threshold') {
    return (
      <Notice tone="warn">
        <b>{agrees ? `Not trusted yet: agrees with people on ${agrees} of labelled grades.` : 'Not trusted yet.'}</b> That is below what is needed. Advisory only. {labelled(cal.labelled_drafts)}
        {cal.reason && ` ${cal.reason}`}
      </Notice>
    )
  }
  return (
    <Notice tone="warn">
      <b>Not calibrated yet: advisory only.</b> A person labels drafts, then the judge's grades are compared with theirs.{cal && ` ${labelled(cal.labelled_drafts)}`}
      {cal?.reason && ` ${cal.reason}`}
    </Notice>
  )
}

function Mark({ g, open, onToggle, controls }: { g: JudgeGrade; open: boolean; onToggle: () => void; controls: string }) {
  const votes = votesText(g)
  return (
    <button type="button" className="jv" data-v={g.verdict} aria-expanded={open} aria-controls={open ? controls : undefined} onClick={onToggle}>
      <span className="jv-label"><Icon name={VERDICT_ICON[g.verdict]} size={13} />{VERDICT_LABEL[g.verdict]}</span>
      {votes && <span className="jv-votes">{votes}</span>}
    </button>
  )
}

/** Why the judge said it: its reason, and the words it quoted. */
function Why({ judge, draft, g, id }: { judge: Judge; draft: string; g: JudgeGrade; id: string }) {
  return (
    <div id={id} className="jv-detail" role="region" aria-label={`Why: ${draft}, ${questionOf(judge, g.id)}`}>
      <p className="mini-h">{questionOf(judge, g.id)}</p>
      <p className="small muted"><b>{draft}</b> · {VERDICT_LABEL[g.verdict]} · votes: {g.votes.pass} pass, {g.votes.fail} fail</p>
      <p>{g.reason || 'The judge gave no reason.'}</p>
      {g.quote && <blockquote className="jv-quote">"{g.quote}"</blockquote>}
    </div>
  )
}

/** The questions down the side, the drafts across the top. A draft that could not be graded has no column. */
function Grid({ judge, drafts, graded }: { judge: Judge; drafts: Draft[]; graded: JudgeDraft[] }) {
  const [open, setOpen] = useState<{ draft: string; id: string } | null>(null)
  const detail = useId()
  const shown = open ? graded.find((d) => d.name === open.draft)?.results.find((r) => r.id === open.id) : undefined
  return (
    <div className="stack-s">
      <div className="sheet jv-scroll">
        <table className="jv-grid">
          <caption className="sr-only">What the judge said about each draft, one question at a time</caption>
          <thead>
            <tr>
              <th scope="col"><span className="sr-only">Question</span></th>
              {graded.map((d) => {
                const now = drafts.find((x) => x.name === d.name)
                return (
                  <th key={d.name} scope="col">
                    {d.name}
                    {now && !sameText(d.sha256, now.sha256) && <span className="chip jv-old" title="The text changed after the judge graded it.">earlier version</span>}
                  </th>
                )
              })}
            </tr>
          </thead>
          <tbody>
            {judge.criteria.map((c) => (
              <tr key={c.id}>
                <th scope="row">{c.question}</th>
                {graded.map((d) => {
                  const g = d.results.find((r) => r.id === c.id)
                  const isOpen = open?.draft === d.name && open.id === c.id
                  return (
                    <td key={d.name}>
                      {g
                        ? <Mark g={g} open={isOpen} controls={detail} onToggle={() => setOpen(isOpen ? null : { draft: d.name, id: c.id })} />
                        : <span className="empty-cell">not graded</span>}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {open && shown && <Why judge={judge} draft={open.draft} g={shown} id={detail} />}
    </div>
  )
}

/** What could not be graded, and why. These are never counted as fails. */
function Ungraded({ drafts }: { drafts: JudgeDraft[] }) {
  const rows = drafts.flatMap((d): { d: JudgeDraft; e: JudgeError | null }[] => (d.errors.length ? d.errors.map((e) => ({ d, e })) : [{ d, e: null }]))
  return (
    <div className="sheet">
      <h4 className="mini-h">Could not grade</h4>
      <ul className="plain-list">
        {rows.map(({ d, e }, i) => (
          <li key={i}>
            <b>{d.name}</b>{typeof e?.run === 'number' && ` (run ${e.run})`}{' '}
            {e ? <><span className="mono">{e.class}</span>: {e.message}</> : 'No grades came back.'}
          </li>
        ))}
      </ul>
    </div>
  )
}

/** What the AI grader said about each draft, one question at a time, with how far it can be trusted. It is advice: a person decides. */
export function JudgeReport({ judge, drafts }: { judge: Judge; drafts: Draft[] }) {
  const graded = judge.drafts.filter(isGraded)
  const ungraded = judge.drafts.filter((d) => !isGraded(d) || d.errors.length > 0)
  const clean = graded.filter((d) => d.passed_all).length
  const u = judge.usage
  const facts = [
    judge.model && `Model ${judge.model}`,
    judge.runs > 0 && `${judge.runs} ${judge.runs === 1 ? 'run' : 'runs'} for each draft`,
    `${num(u.requests)} ${u.requests === 1 ? 'request' : 'requests'}`,
    `${num(u.input_tokens)} tokens in, ${num(u.output_tokens)} out`,
  ].filter(Boolean).join(' · ')
  return (
    <div className="stack">
      <CalibrationLine cal={judge.calibration} />
      <p>
        {graded.length > 0
          ? <><b>{clean} of {graded.length}</b> graded {graded.length === 1 ? 'draft' : 'drafts'} passed every question.</>
          : 'No draft could be graded.'}
        {graded.length > 0 && judge.drafts.length > graded.length && ` ${judge.drafts.length - graded.length} could not be graded.`}
      </p>
      {graded.length > 0 && <Grid judge={judge} drafts={drafts} graded={graded} />}
      {ungraded.length > 0 && <Ungraded drafts={ungraded} />}
      <p className="small muted">{facts}</p>
    </div>
  )
}
