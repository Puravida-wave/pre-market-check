import { useState } from 'react'
import { Disclosure } from './ui'

/** Copy this: a closed box with a one-line summary. What it holds is not drawn until it is open. */
export function DisclosureSample() {
  const [open, setOpen] = useState(false)
  return <Disclosure title="Show the files the run read" open={open} onToggle={setOpen}><p>22 files.</p></Disclosure>
}
