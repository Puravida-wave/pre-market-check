import { Modal } from '../../components/Modal'
import { WhoBody } from './WhoBody'

/**
 * The small form where a person says who they are. It starts with what was said last and the role saved for it. It reads the desk only while it is
 * open.
 */
export function WhoDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Modal open={open} onClose={onClose} title="Say who you are">
      {open && <WhoBody onClose={onClose} />}
    </Modal>
  )
}
