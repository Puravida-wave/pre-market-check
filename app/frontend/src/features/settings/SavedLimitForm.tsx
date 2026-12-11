import { LimitCheck } from './LimitCheck'
import { LimitFill } from './LimitFill'
import type { Limit } from './types'
import type { LimitChange, SetLimit } from './useLimitChange'
import { useLimitForm } from './useLimitForm'

export interface LimitFormProps {
  limit: Limit
  /** The part's one change of a limit: what it answered, and whether it is working. */
  change: LimitChange
  /** Sends the change. The part closes the form when the server says it is set. */
  send: (set: SetLimit) => void
  onClose: () => void
}

/** The form for a person the desk has saved: the hook that holds its two steps is only called once there is a name to set the limit under. */
export function SavedLimitForm({ limit, by, change, send, onClose }: LimitFormProps & { by: string }) {
  const form = useLimitForm(limit, by, change, send)
  return (
    <form
      className="dx-limit-form"
      aria-label={`Change: ${limit.label}`}
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        if (form.step === 'fill') form.review()
        else form.set()
      }}
    >
      <p className="dx-note">The same as ./pm set, under your name.</p>
      {limit.file && <p className="dx-meta">Kept in {limit.file}.</p>}
      {form.step === 'fill'
        ? <LimitFill limit={limit} value={form.value} why={form.why} problem={form.problem} onValue={form.setValue} onWhy={form.setWhy} onClose={onClose} />
        : <LimitCheck limit={limit} typed={form.typed} why={form.why.trim()} by={by} busy={form.busy} onBack={form.back} onClose={onClose} />}
    </form>
  )
}
