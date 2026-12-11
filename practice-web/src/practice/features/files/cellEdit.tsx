import { useEffect, useRef, useState } from 'react'
import { api } from '../../../shared/api'
import { plainMessage } from '../../../shared/api/errors'
import type { CsvFile } from '../../../shared/api/types'
import { Icon } from '../../../shared/ui/Icon'
import { Button } from '../../../shared/ui/ui'
import { validateApprover } from '../../../shared/lib/validation'
import { lastName, useName } from '../../state/name'
import { shortName } from './practice'

// The pieces of changing one cell of a table: click it, the value is selected, then Save, Clear or Cancel.

/** An empty cell is never shown as a zero or a dash: it is a hatched tag. */
export function Cell({ value }: { value: string }) {
  return value === '' ? <span className="empty-cell" role="img" aria-label="empty cell">empty</span> : <>{value}</>
}

/** What a person can do to a CSV file: change one cell, under their name. It returns a plain message, or throws one. */
export type SaveCell = (line: number, column: string, value: string, by: string) => Promise<{ text: string; changed: boolean }>

interface CellMessage {
  tone: 'ok' | 'error'
  text: string
  /** The save changed the file, so the checks have something new to say. */
  saved?: boolean
}

const shown = (v: string) => (v === '' ? 'empty' : v)

/**
 * Saves one cell of a file of a day and says what changed in a plain sentence. `reload` reads the file again.
 */
export function saveCellWith(scenario: string, file: CsvFile, reload: () => void): SaveCell {
  return async (line, column, value, by) => {
    const result = await api.putCell(scenario, { path: file.path, line, column, value, by })
    reload()
    const change = result.changed[0]
    if (!change || change.before === change.after) return { text: 'Nothing changed: the cell already held that value.', changed: false }
    return { text: `Saved. Line ${line}, ${shortName(column)}: ${shown(change.before)} → ${shown(change.after)}.`, changed: true }
  }
}

/** Which cell is open, what is typed in it, and the message after a save. One cell is open at a time. */
export function useCellEditor(onSave?: SaveCell, onRunAgain?: () => Promise<string>) {
  const [editing, setEditing] = useState<{ line: number; col: number } | null>(null)
  const [draft, setDraft] = useState('')
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState<CellMessage | null>(null)
  const [running, setRunning] = useState(false)
  const [by, setBy] = useName()
  // A key press can come twice before the first answer: the ref knows at once, the state a render later.
  const busy = useRef(false)
  // Where the keyboard goes back to when the cell closes.
  const back = useRef<string | null>(null)

  useEffect(() => {
    if (editing !== null || back.current === null) return
    const key = back.current
    back.current = null
    document.querySelector<HTMLElement>(`[data-cell="${key}"]`)?.focus()
  }, [editing])

  const start = (line: number, col: number, value: string) => {
    back.current = `${line}:${col}`
    setBy(lastName())   // the name typed anywhere else since this table opened
    setEditing({ line, col })
    setDraft(value)
    setMessage(null)
  }
  const cancel = () => setEditing(null)
  const dismiss = () => setMessage(null)
  const save = async (column: string) => {
    if (!editing || !onSave || busy.current) return
    const problem = validateApprover(by)
    if (problem) {
      setMessage({ tone: 'error', text: problem })
      return
    }
    busy.current = true
    setSaving(true)
    try {
      const result = await onSave(editing.line, column, draft, by.trim())
      setMessage({ tone: 'ok', text: result.text, saved: result.changed })
      setEditing(null)
    } catch (e) {
      setMessage({ tone: 'error', text: plainMessage(e) })
    } finally {
      busy.current = false
      setSaving(false)
    }
  }
  const runAgain = async () => {
    if (!onRunAgain) return
    setRunning(true)
    try {
      setMessage({ tone: 'ok', text: await onRunAgain() })
    } catch (e) {
      setMessage({ tone: 'error', text: plainMessage(e) })
    } finally {
      setRunning(false)
    }
  }
  return { editing, draft, setDraft, by, setBy, saving, message, running, start, cancel, dismiss, save, runAgain }
}

type CellEditorState =ReturnType<typeof useCellEditor>

/**
 * What happened after a save, and the one button that makes the checks look again. The line stays on the page when it is empty,
 * so a screen reader hears a message that is put into it.
 */
export function CellNote({ message, running, onRunAgain }: { message: CellMessage | null; running: boolean; onRunAgain?: () => void }) {
  return (
    <p className={`cell-note ${message?.tone ?? ''}`} role="status" data-empty={message ? undefined : true}>
      {message && <span>{message.text}</span>}
      {message?.saved && onRunAgain && <Button small variant="primary" busy={running} onClick={onRunAgain}>Run the practice day again</Button>}
    </p>
  )
}

/** A cell that can be changed: the value, as a button, with a dotted line under it and a pencil when the pointer is on it. */
export function CellButton({ header, line, col, value, onStart }: { header: string; line: number; col: number; value: string; onStart: () => void }) {
  return (
    <button type="button" className="cell-btn" data-cell={`${line}:${col}`} aria-label={`Change ${shortName(header)}, line ${line}: ${value === '' ? 'empty' : value}`} onClick={onStart}>
      <span className="cell-val"><Cell value={value} /></span>
      <Icon name="edit" size={12} className="cell-pencil" />
    </button>
  )
}

/** The open cell: just the value, selected. Enter saves and Escape cancels. Save, Clear and Cancel are in the bar under the table. */
export function CellInput({ header, line, editor, onSave }: { header: string; line: number; editor: CellEditorState; onSave: () => void }) {
  const { draft, setDraft, cancel } = editor
  return (
    <input
      className="input mono cell-input"
      autoFocus
      value={draft}
      aria-label={`New value for ${shortName(header)}, line ${line}. Leave it empty to clear the cell.`}
      onFocus={(e) => e.target.select()}
      onChange={(e) => setDraft(e.target.value)}
      onKeyDown={(e) => { if (e.key === 'Enter') onSave(); if (e.key === 'Escape') cancel() }}
    />
  )
}

/**
 * Save, Clear and Cancel for the open cell, in a small row under the table, so the open cell stays the size of its value
 * and the columns beside it stay where they are.
 */
export function CellEditBar({ editor, what, onSave }: { editor: CellEditorState; what: string; onSave: () => void }) {
  const { editing, draft, setDraft, by, setBy, saving, cancel } = editor
  if (!editing) return null
  return (
    <div className="cell-bar" role="group" aria-label="Change this cell">
      <span className="cell-bar-what">{what}</span>
      <input className="input cell-by" autoComplete="off" value={by} placeholder="Your name" aria-label="Your name" onChange={(e) => setBy(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') onSave() }} />
      <button type="button" className="copy copy-main" aria-disabled={saving || undefined} onClick={() => { if (!saving) onSave() }}>{saving ? 'Saving' : 'Save'}</button>
      <button type="button" className="copy" disabled={draft === ''} onClick={() => setDraft('')}>Clear</button>
      <button type="button" className="copy" onClick={cancel}>Cancel</button>
    </div>
  )
}
