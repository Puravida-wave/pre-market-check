import type { Role } from '../../api/meta'

interface RoleChoiceProps {
  /** The desk's roles, or null when they could not be read: there is then nothing to choose. */
  roles: Readonly<Record<string, Role>> | null
  chosen: string
  invalid: boolean
  onChoose: (role: string) => void
}

/** The role, as a row of buttons: a choice among a few is never a list that drops down. Each role is one choice, read out with its label. */
export function RoleChoice({ roles, chosen, invalid, onChoose }: RoleChoiceProps) {
  if (roles === null) return null
  return (
    <fieldset className="dx-role-choice" aria-invalid={invalid}>
      <legend>Your role</legend>
      {Object.entries(roles).map(([id, role]) => (
        <label key={id} className="dx-role-option">
          <input type="radio" name="role" value={id} checked={chosen === id} onChange={() => onChoose(id)} />
          {role.label}
        </label>
      ))}
    </fieldset>
  )
}
