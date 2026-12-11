import { useMeta } from '../../api/meta'
import { WhoForm } from './WhoForm'

/**
 * The form, once the desk has been read: with no list of roles and people there is nothing to say who one is against. It starts from the name said last,
 * or from `start` when a dialog that asked for a name hands one over.
 */
export function WhoBody({ onClose, start }: { onClose: () => void; start?: string }) {
  const meta = useMeta()
  if (meta.data === undefined) {
    return <p className="dx-none">{meta.isError ? `The desk could not be read: ${meta.error.message}` : 'Reading the desk.'}</p>
  }
  return <WhoForm meta={meta.data} onClose={onClose} start={start} />
}
