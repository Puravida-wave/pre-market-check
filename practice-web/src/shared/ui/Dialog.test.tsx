import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { Dialog } from './ui'

const { showModal, close } = HTMLDialogElement.prototype

/** A dialog with a box to type in, which counts how many times it was asked to close. */
function Asking({ closed }: { closed: { times: number } }) {
  const [open, setOpen] = useState(true)
  return (
    <Dialog open={open} title="A note" onClose={() => { closed.times += 1; setOpen(false) }}>
      <input aria-label="Your note" />
    </Dialog>
  )
}

const backdrop = (): HTMLElement => {
  const found = document.querySelector('dialog')
  if (found === null) throw new Error('The dialog is not drawn.')
  return found
}

describe('a dialog closes when a person presses on the page behind it, and not when a press that began inside it ends there', () => {
  beforeEach(() => {
    HTMLDialogElement.prototype.showModal = function showModalStub(this: HTMLDialogElement) { this.setAttribute('open', '') }
    HTMLDialogElement.prototype.close = function closeStub(this: HTMLDialogElement) { this.removeAttribute('open') }
  })
  afterEach(() => {
    cleanup()
    HTMLDialogElement.prototype.showModal = showModal
    HTMLDialogElement.prototype.close = close
  })

  it('closes when the press begins and ends on the page behind', () => {
    const closed = { times: 0 }
    render(<Asking closed={closed} />)
    fireEvent.mouseDown(backdrop())
    fireEvent.click(backdrop())
    expect(closed.times).toBe(1)
  })

  it('keeps what was typed when a person selects text in the box and lets go outside it', () => {
    const closed = { times: 0 }
    render(<Asking closed={closed} />)
    fireEvent.change(screen.getByLabelText('Your note'), { target: { value: 'A long note' } })
    fireEvent.mouseDown(screen.getByLabelText('Your note'))
    fireEvent.click(backdrop())
    expect(closed.times).toBe(0)
    expect(screen.getByLabelText('Your note')).toHaveProperty('value', 'A long note')
  })

  it('does not close when the press began on the page behind and ended inside', () => {
    const closed = { times: 0 }
    render(<Asking closed={closed} />)
    fireEvent.mouseDown(backdrop())
    fireEvent.click(screen.getByLabelText('Your note'))
    expect(closed.times).toBe(0)
  })
})
