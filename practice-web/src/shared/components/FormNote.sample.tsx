import { FormNote } from './FormParts'

/** Copy this: what a form says after it ran: one sentence that it worked, or the one that says why not. Never both for one press. */
export function FormNoteSample() {
  return (
    <>
      <FormNote saved="Saved under Ana Silva." error={null} />
      <FormNote saved={null} error="Write the note first." />
    </>
  )
}
