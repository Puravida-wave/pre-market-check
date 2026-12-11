import { useEffect, useRef } from 'react'
import { api } from '../../../shared/api'
import { plainMessage } from '../../../shared/api/errors'
import type { CsvFile, DayFile } from '../../../shared/api/types'
import { Icon } from '../../../shared/ui/Icon'
import { ErrorState, Skeleton } from '../../../shared/ui/ui'
import { num } from '../../../shared/lib/format'
import { useAsync } from '../../../shared/hooks/useAsync'
import { Cell, CellButton, CellEditBar, CellInput, CellNote, saveCellWith, useCellEditor, type SaveCell } from './cellEdit'
import { shortName } from './practice'
import { runPracticeDay } from './practiceRun'

/** Scroll a row to the middle of its own box. It never scrolls the page. */
function centreRow(box: HTMLElement | null, line: number): void {
  const row = box?.querySelector<HTMLElement>(`[data-line="${line}"]`)
  if (!box || !row) return
  const head = box.querySelector<HTMLElement>('thead')?.offsetHeight ?? 0
  box.scrollTop = Math.max(0, row.offsetTop - head - (box.clientHeight - head) / 2 + row.offsetHeight / 2)
}

/** A column name that may wrap between its words (ApprovedBorrowDollars breaks after Approved and Borrow), so a narrow table still shows every column. */
const wrapAtWords = (name: string) => name.split(/(?=[A-Z][a-z])/).flatMap((part, i) => (i ? [<wbr key={i} />, part] : [part]))

function CsvTable({ file, hitLine, onSave, onRunAgain }: { file: CsvFile; hitLine: number | null; onSave?: SaveCell; onRunAgain?: () => Promise<string> }) {
  const box = useRef<HTMLDivElement>(null)
  const editor = useCellEditor(onSave, onRunAgain)
  const { editing, message, running } = editor
  useEffect(() => {
    if (hitLine !== null) requestAnimationFrame(() => centreRow(box.current, hitLine))
  }, [hitLine, file])
  return (
    <>
      <CellNote message={message} running={running} onRunAgain={onRunAgain ? () => void editor.runAgain() : undefined} />
      <div className="grid-box" ref={box} tabIndex={0} role="region" aria-label={`${file.path}, ${file.rows.length} rows`}>
        <table className="grid" data-editable={onSave ? true : undefined}>
          <thead>
            <tr>
              <th className="ln" scope="col"><span className="sr-only">Line</span>1</th>
              {file.header.map((h, c) => <th key={c} scope="col" title={h}>{wrapAtWords(shortName(h))}</th>)}
            </tr>
          </thead>
          <tbody>
            {file.rows.map((row) => (
              <tr key={row.line} data-line={row.line} data-hit={row.line === hitLine || undefined} aria-current={row.line === hitLine ? 'true' : undefined}>
                <th className="ln" scope="row">{row.line}</th>
                {file.header.map((h, c) => {
                  const value = row.cells[c] ?? ''
                  const open = editing?.line === row.line && editing.col === c
                  return (
                    <td key={c} data-empty={value === '' || undefined} title={`${h}: ${value}`}>
                      {open ? (
                        <CellInput header={h} line={row.line} editor={editor} onSave={() => void editor.save(h)} />
                      ) : onSave ? (
                        <CellButton header={h} line={row.line} col={c} value={value} onStart={() => editor.start(row.line, c, value)} />
                      ) : <Cell value={value} />}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
        {!file.rows.length && <p className="dim small pad">This file has a header and no rows.</p>}
      </div>
      {editing && <CellEditBar editor={editor} what={`Line ${editing.line}, ${shortName(file.header[editing.col] ?? '')}`} onSave={() => void editor.save(file.header[editing.col]!)} />}
    </>
  )
}

function TextLines({ lines, hitLine }: { lines: string[]; hitLine: number | null }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (hitLine !== null) requestAnimationFrame(() => centreRow(box.current, hitLine))
  }, [hitLine, lines])
  return (
    <div className="grid-box" ref={box} tabIndex={0} role="region" aria-label="Lines of the file">
      <ol className="textlines">
        {lines.map((text, i) => (
          <li key={i} data-line={i + 1} data-hit={i + 1 === hitLine || undefined} aria-current={i + 1 === hitLine ? 'true' : undefined}>
            <span className="ln num">{i + 1}</span>
            <span className="line-text">{text === '' ? <span className="empty-cell" role="img" aria-label="empty line">empty</span> : text}</span>
          </li>
        ))}
      </ol>
    </div>
  )
}

/**
 * One file of a day. A line can be marked, and the file opens with it in the middle. When `editable` is set, a person
 * can change one cell at a time; the server decides what may change (the practice borrow data, or a test day).
 */
export function FileView({ scenario, path, line, editable = false }: { scenario: string; path: string; line: number | null; editable?: boolean }) {
  const runAgain = async () => {
    await runPracticeDay(scenario)
    return 'Done. What happened shows what the checks say now.'
  }
  const state = useAsync<DayFile>(() => api.readFile(scenario, path), [scenario, path])
  if (state.status === 'loading' && !state.data) return <Skeleton lines={8} height={18} />
  if (state.status === 'error' || !state.data) return <ErrorState title="This file did not open" message={state.error ?? plainMessage(null)} onRetry={state.reload} />
  const file = state.data
  return (
    <div className="fileview">
      <div className="fv-h">
        <Icon name={file.kind === 'csv' ? 'table' : 'file'} />
        <b className="mono">{file.path}</b>
        <span className="chip">{file.kind === 'csv' ? `${num(file.rows.length)} rows · ${num(file.header.length)} columns` : `${num(file.lines.length)} lines`}</span>
        {line !== null && <span className="chip strong">line {line}</span>}
        {editable && file.kind === 'csv' ? <span className="chip accent">Click a cell to change it</span> : null}
        <span className="hint">Line numbers match your editor{file.kind === 'csv' ? ', so the header is line 1' : ''}.</span>
      </div>
      {file.kind === 'csv' ? <CsvTable file={file} hitLine={line} onSave={editable ? saveCellWith(scenario, file, state.reload) : undefined} onRunAgain={editable ? runAgain : undefined} /> : <TextLines lines={file.lines} hitLine={line} />}
    </div>
  )
}
