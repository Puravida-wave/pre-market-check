import type { Citation, CitationCheck, RunState } from '../../api/types'
import { Button } from '../../components/ui'
import { StatePill } from '../../components/Pills'
import { decidedBy, roleWords } from '../../lib/format'
import { scrubPaths } from '../../lib/paths'
import { OPEN_STATES } from '../../lib/states'
import { fillScenario } from '../../lib/steps'
import { useDesk } from '../../state/desk'
import type { FileTarget } from '../files/FilesTab'
import { flaggedWithChecks } from './items'
import { ItemList } from './ItemList'
import { Sources } from './SourceChips'
import { plural } from '../../lib/format'
import type { TimelineRow } from './timelineModel'

interface Props {
  row: TimelineRow
  run: RunState | null
  day: string
  onOpenFile: (target: FileTarget) => void
  onReview: () => void
}

/**
 * What a step is for, in the words the desk reads. Most steps say what workflow.json says. The checks say it for people who have never
 * seen a check: small programs, one settings file, no AI.
 */
function stepIntro(row: TimelineRow, run: RunState | null): string {
  if (row.key === 'checks') {
    const n = run?.checks.length
    return `${n ? `${n} small programs check` : 'Small programs check'} the morning, one per check. Every limit they use sits in one settings file the desk owns. None of them asks the AI anything, so the same data always gives the same answer.`
  }
  return row.def?.plain ?? ''
}

const citationsOf = (list: Citation[] | undefined) => list ?? []

/** What the step checked about itself, and whether it held: the validation the server sends with each step that has something to read. */
function Validation({ row }: { row: TimelineRow }) {
  const v = row.validation
  if (!v) return null
  return (
    <p className="step-check small" data-ok={v.ok}>
      <b>{v.ok ? 'Checked' : 'Not in order'}:</b> {v.check}. {v.detail && <span className="muted">{scrubPaths(v.detail)}</span>}
    </p>
  )
}

/**
 * What the number check found beyond a pass: the findings that are out of date (a setting moved after they were written: not a failure; the step's own
 * sentence above says which setting), a finding that does not fit its format (a technical failure), a quote or number that is not at its source, and
 * a draft that does not follow the draft format (a note, never a failure).
 */
function NumberCheck({ check }: { check: CitationCheck }) {
  const behind = check.out_of_date
  const others = check.failures.filter((f) => f.rule !== 'format')
  return (
    <>
      {check.status === 'out_of_date' && behind && (
        <div className="stack-s">
          {behind.findings.length > 0 && (
            <ul className="plain-list" aria-label="The findings that are out of date">
              {behind.findings.map((f) => <li key={f.finding_id}><b>{f.finding_id}</b>{f.item_ids.length > 0 && ` (${f.item_ids.join(', ')})`}: {f.problems.join('; ')}</li>)}
            </ul>
          )}
          {behind.new_items.length > 0 && <p className="small muted">Not covered by any finding now: {behind.new_items.join(', ')}.</p>}
        </div>
      )}
      {check.technical_failures.length > 0 && (
        <ul className="plain-list" aria-label="Findings that do not fit their format">
          {check.technical_failures.map((t) => <li key={t.finding_id}><b>{t.finding_id}</b> does not fit the format of its skill{t.skill ? ` (${t.skill.replace(/-/g, ' ')})` : ''}, so it is a technical failure: {t.problems[0]}</li>)}
        </ul>
      )}
      {others.length > 0 && <ul className="plain-list">{others.map((f, i) => <li key={i}>{f.where ? <b>{f.where}: </b> : null}{f.message}</li>)}</ul>}
      {check.draft_format.length > 0 && (
        <p className="small muted">{check.draft_format.length === 1 ? 'One draft does' : `${check.draft_format.length} drafts do`} not follow the draft format ({check.draft_format.map((d) => d.draft.replace(/\.md$/, '')).join(', ')}). A person reads each draft before it is approved.</p>
      )}
    </>
  )
}

/** What a step found, from the run state. Steps that found nothing worth listing show only what they are for. */
function Found({ row, run, onOpenFile, onReview }: Omit<Props, 'day'>) {
  const roles = useDesk((s) => s.desk?.roles)
  if (!run) return null
  switch (row.key) {
    case 'checks': {
      const items = flaggedWithChecks(run)
      return items.length ? <ItemList items={items} onOpenFile={onOpenFile} /> : null
    }
    case 'investigate': {
      const open = run.checks.flatMap((c) => c.items.filter((i) => OPEN_STATES.includes(i.state)).map(() => c.stream))
      const streams = [...new Set(open)]
      return streams.length ? <p>Helpers used: {streams.map((s) => `${s} (${plural(open.filter((o) => o === s).length, 'open item')})`).join(', ')}.</p> : null
    }
    case 'correlate':
      return (
        <ul className="items" aria-label="The findings">
          {(run.findings?.findings ?? []).map((f) => (
            <li key={f.finding_id} className="item" data-s={f.state}>
              <p className="item-head"><b className="item-name">{f.title}</b>{f.owner && <span className="item-check">to {f.owner}</span>}<StatePill state={f.state} /></p>
              <Sources list={citationsOf(f.citations).slice(0, 4).map((c) => ({ file: c.file, line: c.line }))} onOpen={onOpenFile} />
            </li>
          ))}
        </ul>
      )
    case 'cite':
      return run.citation_check ? <NumberCheck check={run.citation_check} /> : null
    case 'classify':
      return run.run ? <p className="small muted">Rules version {run.run.rules_version || 'not recorded'}. Made under the settings {run.run.settings_fingerprint || 'not recorded'}: a limit that changes gives another set.</p> : null
    case 'drafts':
      return <ul className="plain-list">{run.drafts.map((d) => <li key={d.name}><b>{d.name}</b> to {d.owner}</li>)}</ul>
    case 'approval':
      return (
        <>
          <ul className="plain-list">
            {run.drafts.map((d) => (
              <li key={d.name}>
                <b>{d.name}</b>:{' '}
                {d.decision?.standing === 'current'
                  ? `${d.decision.decision} by ${decidedBy(d.decision.by, roleWords(d.decision.role, roles), d.decision.story_at)}${d.decision.note ? `. ${d.decision.note}` : ''}`
                  : 'waiting for a person'}
              </li>
            ))}
          </ul>
          {run.drafts.length > 0 && <Button small onClick={onReview}>Decide the drafts</Button>}
        </>
      )
    case 'recheck':
      return run.changes ? <pre className="changes">{run.changes}</pre> : null
    default:
      return null
  }
}

export function StepDetails({ row, run, day, onOpenFile, onReview }: Props) {
  return (
    <div className="stack-s">
      {stepIntro(row, run) && <p className="small muted">{stepIntro(row, run)}</p>}
      <Validation row={row} />
      <Found row={row} run={run} onOpenFile={onOpenFile} onReview={onReview} />
      {row.def && <p className="small muted run-it">Run it with <code>{fillScenario(row.def.command, day)}</code>. It writes <code>{fillScenario(row.def.writes, day)}</code>.</p>}
    </div>
  )
}
