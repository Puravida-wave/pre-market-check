import { Dialog } from '@shared/ui/ui'
import { useEffect, useLayoutEffect, useRef, type ComponentProps } from 'react'

/**
 * The workshop's dialog (the native element: focus is held inside, Escape closes, the page behind is inert), with one more promise: when it closes,
 * the keyboard goes back to the control that opened it, or to the main area when that control is gone.
 */
export function Modal(props: ComponentProps<typeof Dialog>) {
  const { open } = props
  const opener = useRef<HTMLElement | null>(null)
  // A layout effect runs before the dialog moves the focus into itself, so the control that had it is still known.
  useLayoutEffect(() => {
    if (open) opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
  }, [open])
  useEffect(() => {
    if (!open && opener.current) {
      // A card that was decided moves to another part, so the control that opened the dialog may be gone: the keyboard then goes to the main area,
      // never to the page's body.
      const target = opener.current.isConnected ? opener.current : document.getElementById('dx-main')
      target?.focus()
      opener.current = null
    }
  }, [open])
  return <Dialog {...props} />
}
