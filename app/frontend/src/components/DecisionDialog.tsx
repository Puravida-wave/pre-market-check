import type { ReactNode } from 'react'
import { Modal } from './Modal'

interface DecisionDialogProps<T> {
  target: T | null
  title: (opened: T) => string
  onClose: () => void
  children: (opened: T) => ReactNode
}

/**
 * A decision's second step in a dialog. It is open while `target` is set, and what it holds is made from that value alone, so nothing is guessed when
 * it is not set: the form starts empty each time it opens. `target` is what was opened, and it stays what it was while the dialog is open, whatever the
 * page read since.
 */
export function DecisionDialog<T extends string | object>({ target, title, onClose, children }: DecisionDialogProps<T>) {
  return (
    <Modal open={target !== null} onClose={onClose} title={target === null ? '' : title(target)}>
      {target !== null && children(target)}
    </Modal>
  )
}
