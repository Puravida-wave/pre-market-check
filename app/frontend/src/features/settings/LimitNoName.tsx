import { Button } from '@shared/ui/ui'
import { useWho } from '../who/useWho'

/**
 * A limit is set under a name the desk has saved. With none, the form says so and leads to the name form, which takes this dialog's place: a dialog
 * never opens another over itself.
 */
export function LimitNoName({ label, onClose }: { label: string; onClose: () => void }) {
  const { name, sayWho } = useWho()
  const said = name.trim()
  return (
    <div className="dx-limit-form" role="group" aria-label={`Change: ${label}`}>
      <p>
        {said === ''
          ? 'Nobody has said who they are, so a limit cannot be set under a name yet.'
          : `${said} is not on the desk's list yet, so a limit cannot be set under that name.`}
      </p>
      <p className="dx-actions">
        <Button variant="primary" onClick={() => { onClose(); sayWho() }}>Say who you are</Button>
        <Button variant="ghost" onClick={onClose}>Cancel</Button>
      </p>
    </div>
  )
}
