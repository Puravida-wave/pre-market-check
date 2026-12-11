import { roleWords } from '@shared/lib/format'
import type { Person, Role } from '../../api/meta'
import { DataTable } from '../../components/DataTable'
import { Part } from '../../components/Part'
import { StoryTime } from '../../components/StoryTime'
import { Unread } from '../../components/Unread'
import type { Problem } from '../../lib/problems'
import { mayWords } from './settingsWords'

type RoleRow = Role & { id: string }

/** The roles of the desk, each with what it may do, and the people the desk has saved, each in a role and since when. */
interface PeoplePartProps {
  roles: Record<string, Role> | null
  people: readonly Person[] | null
  problems: readonly Problem[]
}

export function PeoplePart({ roles, people, problems }: PeoplePartProps) {
  const rows: RoleRow[] | null = roles === null ? null : Object.entries(roles).map(([id, role]) => ({ id, ...role }))
  return (
    <Part title="People and roles">
      {rows === null && <Unread part="roles" problems={problems} />}
      {rows !== null && (
        <DataTable<RoleRow>
          rows={rows}
          keyOf={(role) => role.id}
          opens={{ title: (role) => role.label }}
          columns={[{ head: 'Role', names: true, cell: (role) => role.label }, { head: 'May', cell: (role) => mayWords(role.may) }]}
        />
      )}
      {people === null && <Unread part="people" problems={problems} />}
      {people !== null && people.length === 0 && <p className="dx-none">Nobody has said who they are on this desk yet.</p>}
      {people !== null && people.length > 0 && (
        <DataTable<Person>
          rows={people}
          keyOf={(person) => person.name}
          opens={{ title: (person) => person.name }}
          columns={[
            { head: 'Name', names: true, cell: (person) => person.name },
            { head: 'Role', cell: (person) => roleWords(person.role, roles) },
            { head: 'Saved', cell: (person) => <StoryTime story={person.story_at} at={person.set_at} /> },
          ]}
        />
      )}
    </Part>
  )
}
