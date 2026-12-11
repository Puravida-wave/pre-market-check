import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NoteForm, forgetNotes } from './NoteForm'

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
})
afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

const kept = () => Object.keys(localStorage).sort()

describe('forgetting the notes kept in this browser', () => {
  it('removes every note, whatever its id, and leaves what else is kept in the browser', () => {
    localStorage.setItem('pm-note-script-gap', 'Who has acknowledged the alerts?')
    localStorage.setItem('pm-note-on-its-own', 'Never.')
    localStorage.setItem('pm-note-', 'a note with an empty id')
    localStorage.setItem('pm-side-rail', 'hidden')
    localStorage.setItem('pm-notes', 'not a note')
    localStorage.setItem('other', 'x')
    sessionStorage.setItem('pm-note-script-gap', 'the session is not the notes')
    forgetNotes()
    expect(kept()).toEqual(['other', 'pm-notes', 'pm-side-rail'])
    expect(localStorage.getItem('pm-side-rail')).toBe('hidden')
    expect(sessionStorage.getItem('pm-note-script-gap')).toBe('the session is not the notes')
  })

  it('has nothing to remove when no note was written, and keeps the rest', () => {
    localStorage.setItem('pm-side-info', 'hidden')
    expect(() => forgetNotes()).not.toThrow()
    expect(kept()).toEqual(['pm-side-info'])
  })

  it('gives an empty box to a note box opened after it', () => {
    localStorage.setItem('pm-note-script-gap', 'Who has acknowledged the alerts?')
    const question = "Which morning question can't the script answer?"
    const view = render(<NoteForm id="script-gap" question={question} />)
    expect((screen.getByLabelText(/^Which morning question/) as HTMLTextAreaElement).value).toBe('Who has acknowledged the alerts?')
    view.unmount()
    forgetNotes()
    render(<NoteForm id="script-gap" question={question} />)
    expect((screen.getByLabelText(/^Which morning question/) as HTMLTextAreaElement).value).toBe('')
  })

  it('does not throw when the browser will not remove a key', () => {
    localStorage.setItem('pm-note-script-gap', 'kept')
    const remove = vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => { throw new Error('blocked') })
    expect(() => forgetNotes()).not.toThrow()
    expect(remove).toHaveBeenCalledWith('pm-note-script-gap')
  })

  it('does not throw when the browser will not give its storage at all', () => {
    const storage = vi.spyOn(window, 'localStorage', 'get').mockImplementation(() => { throw new DOMException('The operation is insecure.', 'SecurityError') })
    expect(() => forgetNotes()).not.toThrow()
    expect(storage).toHaveBeenCalled()   // the storage was asked for, and refused
  })
})
