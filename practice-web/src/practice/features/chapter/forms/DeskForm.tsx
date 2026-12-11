import { useEffect, useState } from 'react'
import { api } from '../../../../shared/api'
import { plainMessage } from '../../../../shared/api/errors'
import { Button, Notice } from '../../../../shared/ui/ui'
import { validateApprover } from '../../../../shared/lib/validation'
import { deskStore, rolesOf, takeDesk, useDesk } from '../../../state/desk'
import { useName } from '../../../state/name'
import { Field, FormNote, NameField } from '../../../../shared/components/FormParts'
import { useSubmit } from './useSubmit'

/** Step 0, you and your desk: who you are, what you do on the desk, and whether you code. The name goes on every limit, decision and answer after this. `onSaved` reads the job card again, which the server fills in with the name. */
export function DeskForm({ onSaved }: { onSaved: () => void }) {
  const roles = rolesOf(useDesk((s) => s.desk))
  const me = useDesk((s) => s.me)
  const [name, setName] = useName()
  const [role, setRole] = useState(me?.role ?? '')
  const [codes, setCodes] = useState<boolean | null>(me ? me.codes : null)
  const [tried, setTried] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const { busy, error, saved, submit } = useSubmit()
  const hasRoles = Object.keys(roles).length > 0
  // The roles are the desk's own, from the server. When they have not arrived, ask again here, and say so if they still do not.
  useEffect(() => {
    if (hasRoles) return
    api.desk().then((desk) => { takeDesk(desk); setLoadError(null) }, (e: unknown) => setLoadError(plainMessage(e)))
  }, [hasRoles])
  // Someone who said who they are before comes back to their own answer, once the desk has told us.
  useEffect(() => {
    if (me && role === '' && codes === null) {
      setRole(me.role)
      setCodes(me.codes)
    }
  }, [me, role, codes])
  const problem = validateApprover(name) ?? (role === '' ? 'Choose your role.' : codes === null ? 'Say whether you code.' : null)
  const save = () => {
    setTried(true)
    if (problem || codes === null) return
    void submit(async () => {
      const desk = await api.putDesk({ name: name.trim(), role, codes, by: name.trim() })
      takeDesk(desk)
      onSaved()
      const saved = deskStore.get().me
      return `Saved. You are ${saved?.name ?? name.trim()}, ${roles[role]?.label ?? role}.`
    })
  }
  return (
    <form className="task-form" onSubmit={(e) => { e.preventDefault(); save() }}>
      <NameField value={name} onChange={setName} invalid={tried && validateApprover(name) !== null} />
      <Field label="Your role">
        {(id) => (
          <select id={id} className="select" value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="">Choose</option>
            {Object.entries(roles).map(([key, r]) => <option key={key} value={key}>{r.label}</option>)}
          </select>
        )}
      </Field>
      <fieldset className="choice">
        <legend>Do you code?</legend>
        <label><input type="radio" name="codes" checked={codes === true} onChange={() => setCodes(true)} /> Yes</label>
        <label><input type="radio" name="codes" checked={codes === false} onChange={() => setCodes(false)} /> No</label>
      </fieldset>
      {loadError && !hasRoles && <Notice tone="danger">The roles of the desk did not load: {loadError}</Notice>}
      {tried && problem && <p className="error-text" role="alert">{problem}</p>}
      <div><Button variant="primary" busy={busy} onClick={save}>Save who I am</Button></div>
      <FormNote saved={saved} error={error} />
    </form>
  )
}
