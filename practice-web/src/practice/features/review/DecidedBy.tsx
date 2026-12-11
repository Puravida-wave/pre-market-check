import { roleWords } from '../../../shared/lib/format'
import { useDesk } from '../../state/desk'

/** Who decided, in the role they had saved, and when in the time of the story: "Ana Ruiz, AOMC analyst, 07:54". A part the record does not have is left out. */
export function DecidedBy({ by, role, storyAt }: { by: string; role: string; storyAt: string }) {
  const roles = useDesk((s) => s.desk?.roles)
  return <><b>{by}</b>{role && `, ${roleWords(role, roles)}`}{storyAt && <>, <span className="mono">{storyAt}</span></>}</>
}
