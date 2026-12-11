import { roleWords } from '@shared/lib/format'
import { useMeta } from '../../api/meta'
import { useWho } from './useWho'
import './who.css'

/** The first letter of each word of a name: "Ana Ruiz" is "AR". Letters only, never a number of the desk's. */
const initialsOf = (name: string): string => name.split(/\s+/).filter(Boolean).map((word) => word.charAt(0).toUpperCase()).join('')

/** Who is at this page, as initials, name and role. A press opens the form where a person says who they are. */
export function WhoButton() {
  const { name, me, sayWho } = useWho()
  const roles = useMeta().data?.roles ?? null
  const said = name.trim()
  if (said === '') return <button type="button" className="dx-me" onClick={sayWho}>Say who you are</button>
  const role = me === null ? 'role not saved' : roleWords(me.role, roles)
  return (
    <button type="button" className="dx-me" onClick={sayWho} aria-label={`${said}, ${role}. Change who you are`}>
      <span className="dx-initials" aria-hidden="true">{initialsOf(said)}</span>
      <span aria-hidden="true">{said} · {role}</span>
    </button>
  )
}
