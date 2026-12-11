import { Field, FormNote } from '@shared/components/FormParts'
import { Button } from '@shared/ui/ui'
import { validateApprover } from '@shared/lib/validation'
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useApi } from '../../api/context'
import { useChange } from '../../api/change'
import { metaQuery, type Meta, type Person } from '../../api/meta'
import { findPerson } from './identity'
import { RoleChoice } from './RoleChoice'
import { useWho } from './useWho'
import './who.css'

/** What the form says when the desk's roles could not be read: with no list there is nothing to choose, and nobody can be saved. */
const NO_ROLES = 'The desk could not read its roles, so no role can be chosen.'

/** The role the choice shows: the one picked, else the role the desk saved for this name, else nothing picked. */
const roleShown = (chosen: string, person: Person | null): string => (chosen !== '' || person === null ? chosen : person.role)

/**
 * Where a person says who they are: a name and a role from the desk's own list. It is saved with PUT /desk, under that name, and nothing else. It starts
 * from the name said last, unless it is handed another to start from.
 */
export function WhoForm({ meta, onClose, start }: { meta: Meta; onClose: () => void; start?: string }) {
  const { name: said, setName: say } = useWho()
  const api = useApi()
  const queryClient = useQueryClient()
  const [name, setName] = useState(start ?? said)
  const [chosen, setChosen] = useState('')
  const [tried, setTried] = useState(false)
  const person = findPerson(meta.people, name)
  const role = roleShown(chosen, person)
  const problem = validateApprover(name) ?? (role !== '' ? null : meta.roles === null ? NO_ROLES : 'Choose your role.')
  const save = useChange((sending, body: { name: string; role: string; by: string; codes?: boolean }) => sending.put('/api/desk', { body }))

  const submit = () => {
    setTried(true)
    if (problem !== null) return
    const clean = name.trim()
    save.mutate({ name: clean, role, by: clean, ...(person === null ? {} : { codes: person.codes }) }, {
      onSuccess: (desk) => {
        // The desk answers with its people and roles as they are now: the bar says the role at once, not when the next read comes.
        queryClient.setQueryData(metaQuery(api).queryKey, { ...meta, people: desk.people, roles: desk.roles })
        say(clean)
        onClose()
      },
    })
  }

  return (
    <form onSubmit={(event) => { event.preventDefault(); submit() }}>
      <p className="hint">
        Your name and role are saved on the desk&apos;s list, and nothing else changes. A decision is always recorded under the name saved here. This page
        does not remember you after it is closed.
      </p>
      <Field label="Your name">
        {(id) => (
          <input
            id={id}
            className="input"
            autoComplete="off"
            value={name}
            placeholder="First and last name"
            aria-invalid={tried && validateApprover(name) !== null}
            onChange={(event) => setName(event.target.value)}
          />
        )}
      </Field>
      <RoleChoice roles={meta.roles} chosen={role} invalid={tried && role === ''} onChoose={setChosen} />
      {meta.roles === null && <p className="dx-none">{NO_ROLES}</p>}
      {meta.people === null && <p className="dx-none">The desk could not read its list of people, so no name is suggested.</p>}
      {tried && problem !== null && <p className="error-text" role="alert">{problem}</p>}
      <FormNote saved={null} error={save.error?.message ?? null} />
      <div className="row">
        <Button onClick={onClose}>Cancel</Button>
        <Button type="submit" variant="primary" busy={save.isPending}>Save who I am</Button>
      </div>
    </form>
  )
}
