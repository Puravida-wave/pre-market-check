import { useEffect, type ReactNode } from 'react'
import { Modal } from './Modal'
import './drawer.css'

interface DetailPanelProps {
  open: boolean
  title: string
  onClose: () => void
  children: ReactNode
}

/**
 * The panel on the right: the one place the page shows the detail of a thing, over any screen (Figma 24:91). It is the shared drawer, so it keeps the
 * keyboard inside while it is open, closes with Escape or its ×, and gives the keyboard back to the control that opened it. It closes when the address
 * moves away from where it was opened (a link in it, or the Back button), so it never stays open over a screen it did not come from. Nothing opens
 * inside it: what it shows that opens a dialog closes it first.
 */
export function DetailPanel({ open, title, onClose, children }: DetailPanelProps) {
  useEffect(() => {
    if (!open) return undefined
    const openedAt = window.location.hash
    const onMove = () => {
      if (window.location.hash !== openedAt) onClose()
    }
    window.addEventListener('hashchange', onMove)
    return () => window.removeEventListener('hashchange', onMove)
  }, [open, onClose])
  return (
    <Modal open={open} onClose={onClose} title={title} side>
      <div className="dx-drawer">{children}</div>
    </Modal>
  )
}
