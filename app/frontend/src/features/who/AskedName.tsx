import { Button, Notice } from '@shared/ui/ui'
import { useMeta } from '../../api/meta'
import { NOBODY, SAY_WHO, savedWords, UNREAD, unsavedWords } from './askWords'
import { askedAbout } from './identity'

interface AskedNameProps {
  /** The name in the box. */
  by: string
  /** Opens the form where a person says who they are, starting from the name in the box. */
  onSayWho: (start: string) => void
}

/**
 * What the desk says of the name in the box, as it is typed, before anything is sent: the saved person and their role, or that the name is not saved
 * (or that there is none) with the button that opens the form where a person says who they are, or that the desk's people could not be read. Nothing
 * is said while the desk is being read. It only says: the server decides when the form is sent, and its refusal is still shown.
 */
export function AskedName({ by, onSayWho }: AskedNameProps) {
  const meta = useMeta()
  if (meta.data === undefined) return meta.isError ? <p className="dx-meta">{UNREAD}</p> : null
  const asked = askedAbout(meta.data.people, by)
  switch (asked.kind) {
    case 'saved':
      return <Notice tone="ok">{savedWords(asked.person, meta.data.roles)}</Notice>
    case 'unread':
      return <p className="dx-meta">{UNREAD}</p>
    case 'blank':
    case 'unsaved':
      return (
        <Notice tone="warn">
          <p>{asked.kind === 'blank' ? NOBODY : unsavedWords(asked.name)}</p>
          <p className="dx-actions"><Button small onClick={() => onSayWho(by)}>{SAY_WHO}</Button></p>
        </Notice>
      )
  }
}
