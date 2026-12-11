import { roleWords } from '@shared/lib/format'
import { useMeta } from '../api/meta'

/** The role a person saved, as the desk names it. A person nobody saved a role for has none, and the page says so instead of leaving a gap. */
export const roleSaid = (role: string | null | undefined, roles: Record<string, { label: string }> | null): string => (
  role ? roleWords(role, roles) : 'role not recorded'
)

/** Who said it: the name, and the role as the desk names it. A person nobody saved a role for has none, and the page says so instead of leaving a gap. */
export function WhoSaid({ by, role }: { by: string; role: string | null | undefined }) {
  const roles = useMeta().data?.roles ?? null
  return <>{by}, {roleSaid(role, roles)}</>
}
