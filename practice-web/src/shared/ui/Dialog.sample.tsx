import { useState } from 'react'
import { Button, Dialog } from './ui'

/** Copy this: a dialog that opens from a button, shows a heading and a close button, and gives the keyboard back when it is closed. */
export function DialogSample() {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button onClick={() => setOpen(true)}>Open the dialog</Button>
      <Dialog open={open} onClose={() => setOpen(false)} title="Say who you are" footer={<Button variant="primary" onClick={() => setOpen(false)}>Done</Button>}>
        <p>Your name is kept with what you decide.</p>
      </Dialog>
    </>
  )
}
