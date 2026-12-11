import { useEffect, useId, useRef, type ButtonHTMLAttributes, type ReactNode } from 'react'
import { Icon, type IconName } from './Icon'
import { Spinner } from '../components/Pills'

// ---- button ---------------------------------------------------------------------------------------------------
interface ButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'disabled'> {
  variant?: 'default' | 'primary' | 'ghost' | 'danger'
  small?: boolean
  icon?: IconName
  busy?: boolean
  /** Off, but still reachable by keyboard, so the reason can be read. */
  unavailable?: boolean
  /** The reason it is off. Shown as a tooltip and read out. */
  why?: string
}

export function Button({ variant = 'default', small, icon, busy, unavailable, why, className, children, onClick, ...rest }: ButtonProps) {
  const off = Boolean(unavailable || busy)
  const reason = useId()
  return (
    <>
      <button
        type="button"
        {...rest}
        className={['btn', variant !== 'default' ? `btn-${variant}` : '', small ? 'btn-sm' : '', className ?? ''].filter(Boolean).join(' ')}
        aria-disabled={off || undefined}
        data-busy={busy || undefined}
        title={unavailable && why ? why : rest.title}
        aria-describedby={unavailable && why ? reason : rest['aria-describedby']}
        onClick={(event) => {
          if (off) {
            event.preventDefault()
            return
          }
          onClick?.(event)
        }}
      >
        {busy ? <Spinner /> : icon ? <Icon name={icon} /> : null}
        {children}
      </button>
      {unavailable && why && <span id={reason} className="sr-only">{why}</span>}
    </>
  )
}

// ---- notices and states -----------------------------------------------------------------------------------------
export function Notice({ tone = 'info', icon, children }: { tone?: 'info' | 'warn' | 'danger' | 'ok'; icon?: IconName; children: ReactNode }) {
  const name: IconName = icon ?? (tone === 'danger' ? 'x-circle' : tone === 'warn' ? 'alert' : tone === 'ok' ? 'check-circle' : 'info')
  return (
    <div className={`notice ${tone === 'info' ? '' : tone}`} role={tone === 'danger' ? 'alert' : undefined}>
      <Icon name={name} />
      <div className="grow">{children}</div>
    </div>
  )
}

export function Empty({ icon = 'folder', title, children }: { icon?: IconName; title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <Icon name={icon} />
      <div className="stack-s" style={{ alignItems: 'center' }}>
        <h3>{title}</h3>
        {children && <p>{children}</p>}
      </div>
    </div>
  )
}

export function ErrorState({ title = 'This did not load', message, onRetry }: { title?: string; message: string; onRetry?: () => void }) {
  return (
    <div className="empty error" role="alert">
      <Icon name="x-circle" />
      <h3>{title}</h3>
      <p>{message}</p>
      {onRetry && <Button small icon="refresh" onClick={onRetry}>Try again</Button>}
    </div>
  )
}

export function Skeleton({ lines = 3, height = 14 }: { lines?: number; height?: number }) {
  return (
    <div className="stack-s" aria-busy="true" aria-label="Loading">
      {Array.from({ length: lines }, (_, i) => (
        <span key={i} className="skel" style={{ height, width: `${100 - ((i * 17) % 40)}%` }} />
      ))}
    </div>
  )
}

// ---- dialog (the native element: focus is trapped, Escape closes, the page behind is inert) --------------------------
export function Dialog({ open, onClose, title, children, footer, width, full, side }: {
  open: boolean
  onClose: () => void
  title: string
  children: ReactNode
  footer?: ReactNode
  width?: number
  /** Fill the whole window. */
  full?: boolean
  /** A drawer on the right edge, as tall as the window, for reading one thing beside the page. */
  side?: boolean
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  // A press closes the dialog only when it began on the page behind it as well as ended there: a person who selects text in a box and lets go outside it keeps what they typed.
  const pressedBehind = useRef(false)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    if (open && !el.open) el.showModal()
    if (!open && el.open) el.close()
  }, [open])
  return (
    <dialog
      ref={ref}
      className={full ? 'dialog full' : side ? 'dialog side' : 'dialog'}
      aria-labelledby={titleId}
      style={width ? { width: `min(${width}px, calc(100vw - 32px))` } : undefined}
      onClose={onClose}
      onCancel={(e) => {
        e.preventDefault()
        onClose()
      }}
      onMouseDown={(e) => {
        pressedBehind.current = e.target === ref.current
      }}
      onClick={(e) => {
        if (pressedBehind.current && e.target === ref.current) onClose()
        pressedBehind.current = false
      }}
    >
      {open && (
        <>
          <div className="dialog-h">
            <h2 id={titleId}>{title}</h2>
            <Button variant="ghost" small icon="x" aria-label="Close" onClick={onClose} />
          </div>
          <div className="dialog-b">{children}</div>
          {footer && <div className="dialog-f">{footer}</div>}
        </>
      )}
    </dialog>
  )
}

// ---- disclosure -----------------------------------------------------------------------------------------------------
/** A closed box with a one-line summary. Its content is drawn only while it is open. The page decides whether it starts open. */
export function Disclosure({ title, open, onToggle, children }: { title: string; open: boolean; onToggle: (open: boolean) => void; children: ReactNode }) {
  return (
    <details className="log" open={open} onToggle={(e) => onToggle(e.currentTarget.open)}>
      <summary>{title}</summary>
      {open && children}
    </details>
  )
}
