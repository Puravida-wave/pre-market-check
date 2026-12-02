import type { ActivityEvent, RunState } from '../../api/types'
import { isBlocked, plural, timeUtc } from '../../lib/format'
import type { FileTarget } from '../files/FilesTab'
import { checksRun, whoOf } from './calls'

/** How many calls and how many files are shown. */
const LAST_CALLS = 12
const LAST_FILES = 12

interface Props {
  /** The run on disk. It is shown only when a call of this exercise ran the checks. */
  run: RunState | null
  day: string
  activity: ActivityEvent[]
  /** What the session's own Claude is on this page: Claude Code in the terminal, or the lead of the agents. */
  lead: string
  /** The log of calls could not be read. */
  unread?: boolean
  onOpenFile: (target: FileTarget) => void
}

/** The path a logged call names: "read inputs/practice/alerts_check.csv" and "asked to edit tests/test_borrow_rule.py" give the path. */
const pathOf = (text: string): string => text.replace(/^(?:asked to \S+|\S+)\s+/, '').trim()

/** The newest first, each path once. */
function unique(paths: string[]): string[] {
  return [...new Set([...paths].reverse())].slice(0, LAST_FILES)
}

/**
 * DOCUMENTS and LOGS: the files Claude Code and the agents opened and wrote, and apart from those the files Claude Code asked a person to let it
 * change, each one opening, and the calls they and the code made, with who made
 * each, taken from the guard's log. Under them, the run of the code checks, when a call of this exercise ran them: the command as it was typed and
 * what each step did. The page hands it only what happened since this exercise was first opened in this visit, so nothing here is an earlier
 * session's, and nothing is written by hand.
 */
export function WhatRan({ run, day, activity, lead, unread, onOpenFile }: Props) {
  const calls = activity.filter((e) => e.source === 'hook' || e.source === 'agent' || e.source === 'engine')
  const files = calls.filter((e) => e.source !== 'engine')
  const opened = unique(files.filter((e) => e.kind === 'read').map((e) => pathOf(e.text)))
  // A write Claude Code asked the person about is not known to have happened: the person may have said no.
  const wrote = unique(files.filter((e) => e.kind === 'write' && !e.asked).map((e) => pathOf(e.text)))
  const asked = unique(files.filter((e) => e.kind === 'write' && e.asked).map((e) => pathOf(e.text)))
  // The last calls, and before them every call that was stopped: a stop is never dropped for being old.
  const last = calls.filter((e, i) => i >= calls.length - LAST_CALLS || isBlocked(e))
  const stopped = last.filter(isBlocked).length
  const checks = calls.map(checksRun).reverse().find((c) => c !== null) ?? null
  const info = checks ? run?.run : undefined
  const steps = run && checks ? run.steps.filter((s) => s.who === 'code' && s.status === 'done' && s.summary) : []
  const inputs = info?.inputs ?? []
  const input = `inputs/${day}/`
  const chip = (path: string) => (path.startsWith(input) && path.endsWith('.csv')
    ? <button type="button" className="cite" aria-label={`Open ${path}`} onClick={() => onOpenFile({ file: path.slice(input.length), line: null })}>{path}</button>
    : <span className="cite">{path}</span>)
  if (!calls.length) {
    return (
      <section className="evidence" aria-label="Documents and logs">
        <h2 className="eyebrow">Documents · Logs</h2>
        <p className="happened-todo">{unread ? 'The log of calls could not be read. Reload the page: until then nothing that runs can show here.' : 'Nothing has run in this exercise yet. The files that are opened and written, and the log of every call, appear here.'}</p>
      </section>
    )
  }
  return (
    <section className="evidence" aria-label="Documents and logs">
      <div className="evidence-part">
        <h2 className="eyebrow">Documents</h2>
        {opened.length > 0 && <p className="evidence-line">Opened · {opened.map((p) => <span key={p}>{chip(p)}</span>)}</p>}
        {wrote.length > 0 && <p className="evidence-line">Written · {wrote.map((p) => <span key={p}>{chip(p)}</span>)}</p>}
        {asked.length > 0 && <p className="evidence-line">Asked to change, yours to allow · {asked.map((p) => <span key={p}>{chip(p)}</span>)}</p>}
        {inputs.length > 0 && (
          <details className="evidence-more">
            <summary>The checks read {inputs.length} files</summary>
            <ul className="evidence-files">
              {inputs.map((f) => (
                <li key={f.file}>
                  <button type="button" className="cite" aria-label={`Open ${f.file}`} onClick={() => onOpenFile({ file: f.file, line: null })}>{f.file} · {f.rows} {f.rows === 1 ? 'row' : 'rows'}</button>
                </li>
              ))}
            </ul>
          </details>
        )}
      </div>
      <div className="evidence-part">
        <h2 className="eyebrow">Logs</h2>
        <ol className="evidence-log" aria-label={`${last.length > LAST_CALLS ? `The last ${LAST_CALLS} calls and the stopped ones before them` : last.length === 1 ? 'The last call' : `The last ${last.length} calls`}${stopped ? `, ${stopped} stopped` : ''}`}>
          {last.map((e) => (
            <li key={e.seq} data-blocked={isBlocked(e) || undefined}>
              <span className="evidence-time">{timeUtc(e.ts)}</span> <b>{whoOf(e, lead)} </b>{e.text}
              {isBlocked(e) && <span className="chip log-blocked">stopped</span>}
            </li>
          ))}
        </ol>
        {info && (
          <details className="evidence-more">
            <summary>The run of the checks · {plural(steps.length, 'step')}, {timeUtc(info.started_at)}</summary>
            {checks?.command && <p className="evidence-cmd"><span aria-hidden="true">$ </span>{checks.command}</p>}
            <ol className="evidence-steps">
              {steps.map((s) => <li key={s.n}><b>{s.name}.</b> {s.summary}</li>)}
            </ol>
          </details>
        )}
      </div>
    </section>
  )
}
