import { useState } from 'react'
import { api } from '../../../../shared/api'
import { BORROW_LIMIT_SETTING } from '../../../chapters/content'
import { Button } from '../../../../shared/ui/ui'
import { validateApprover } from '../../../../shared/lib/validation'
import { useName } from '../../../state/name'
import { Field, FormNote, NameField } from '../../../../shared/components/FormParts'
import { useSubmit } from './useSubmit'

/** The lowest share of a borrow request the room accepts: a number from 0.01 to 1.00, with a name next to it. */
export function limitProblem(text: string): string | null {
  const value = Number(text)
  return text.trim() === '' || Number.isNaN(value) || value < 0.01 || value > 1 ? 'Type a share from 0.01 to 1.00, such as 0.85.' : null
}

export function LimitForm({ onSaved }: { onSaved: () => void }) {
  const [value, setValue] = useState('')
  const [by, setBy] = useName()
  const [why, setWhy] = useState('')
  const [tried, setTried] = useState(false)
  const { busy, error, saved, submit } = useSubmit()
  const problem = limitProblem(value) ?? validateApprover(by)
  const save = () => {
    setTried(true)
    if (problem) return
    void submit(async () => {
      const setting = await api.putSetting({ key: BORROW_LIMIT_SETTING, value: Number(value), by: by.trim(), ...(why.trim() ? { why: why.trim() } : {}) })
      onSaved()
      return `Saved: ${setting.label}, ${setting.value}, set by ${setting.set_by}.`
    })
  }
  return (
    <form className="task-form" onSubmit={(e) => { e.preventDefault(); save() }}>
      <Field label="Lowest share of a borrow request you accept">
        {(id) => <input id={id} className="input" inputMode="decimal" value={value} placeholder="0.85" aria-invalid={tried && limitProblem(value) !== null} onChange={(e) => setValue(e.target.value)} />}
      </Field>
      <NameField value={by} onChange={setBy} invalid={tried && validateApprover(by) !== null} />
      <Field label="Why (optional)">
        {(id) => <input id={id} className="input" value={why} placeholder="Use the room's number from the poll." onChange={(e) => setWhy(e.target.value)} />}
      </Field>
      {tried && problem && <p className="error-text" role="alert">{problem}</p>}
      <div><Button variant="primary" busy={busy} onClick={save}>Save the limit</Button></div>
      <FormNote saved={saved} error={error} />
    </form>
  )
}
