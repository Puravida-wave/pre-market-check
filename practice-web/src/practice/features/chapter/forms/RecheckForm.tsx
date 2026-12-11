import { useState } from 'react'
import { api } from '../../../../shared/api'
import { plusMinutes } from '../../../../shared/lib/clock'
import { RECHECK_CHOICES, RECHECK_DEFAULT, RECHECK_SETTING } from '../../../chapters/content'
import { Button } from '../../../../shared/ui/ui'
import { validateApprover } from '../../../../shared/lib/validation'
import { useName } from '../../../state/name'
import { Field, FormNote, NameField } from '../../../../shared/components/FormParts'
import { useSubmit } from './useSubmit'

/** When the system looks at a broker again: 5 or 10 minutes after the check at `clock`, with a name next to it. Either lands before London opens. */
export function RecheckForm({ clock, onSaved }: { clock: string; onSaved: () => void }) {
  const [minutes, setMinutes] = useState(RECHECK_DEFAULT)
  const [by, setBy] = useName()
  const [tried, setTried] = useState(false)
  const { busy, error, saved, submit } = useSubmit()
  const problem = validateApprover(by)
  const save = () => {
    setTried(true)
    if (problem) return
    void submit(async () => {
      const setting = await api.putSetting({ key: RECHECK_SETTING, value: minutes, by: by.trim() })
      onSaved()
      return `Saved: check again at ${plusMinutes(clock, minutes)}, set by ${setting.set_by}.`
    })
  }
  return (
    <form className="task-form" onSubmit={(e) => { e.preventDefault(); save() }}>
      <Field label="Check UBS again after">
        {(id) => (
          <select id={id} className="select" value={minutes} onChange={(e) => setMinutes(Number(e.target.value))}>
            {RECHECK_CHOICES.map((m) => <option key={m} value={m}>{m} minutes, at {plusMinutes(clock, m)}</option>)}
          </select>
        )}
      </Field>
      <NameField value={by} onChange={setBy} invalid={tried && problem !== null} />
      {tried && problem && <p className="error-text" role="alert">{problem}</p>}
      <div><Button variant="primary" busy={busy} onClick={save}>Save when to check again</Button></div>
      <FormNote saved={saved} error={error} />
    </form>
  )
}
