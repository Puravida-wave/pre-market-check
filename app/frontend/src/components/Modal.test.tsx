import { fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'
import { Modal } from './Modal'

function Opening({ keepOpener = true }: { keepOpener?: boolean }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <main id="dx-main" tabIndex={-1} />
      {keepOpener && <button type="button" onClick={() => setOpen(true)}>Open it</button>}
      <button type="button" onClick={() => setOpen(true)}>Another</button>
      <Modal open={open} onClose={() => setOpen(false)} title="A dialog">
        <button type="button" onClick={() => setOpen(false)}>Done</button>
      </Modal>
    </>
  )
}

describe('a dialog of the page', () => {
  it('gives the keyboard back to the control that opened it, when it closes', () => {
    render(<Opening />)
    const opener = screen.getByRole('button', { name: 'Open it' })
    opener.focus()
    fireEvent.click(opener)
    fireEvent.click(screen.getByRole('button', { name: 'Done' }))
    expect(document.activeElement).toBe(opener)
  })

  it('gives it to the control that did open it, not to the first one', () => {
    render(<Opening />)
    const other = screen.getByRole('button', { name: 'Another' })
    other.focus()
    fireEvent.click(other)
    fireEvent.click(screen.getByRole('button', { name: 'Done' }))
    expect(document.activeElement).toBe(other)
  })

  it('gives it to the main area when the control that opened it is gone, never to the body of the page', () => {
    const { rerender } = render(<Opening />)
    const opener = screen.getByRole('button', { name: 'Open it' })
    opener.focus()
    fireEvent.click(opener)
    rerender(<Opening keepOpener={false} />)
    fireEvent.click(screen.getByRole('button', { name: 'Done' }))
    expect(document.activeElement).toBe(document.getElementById('dx-main'))
  })
})
