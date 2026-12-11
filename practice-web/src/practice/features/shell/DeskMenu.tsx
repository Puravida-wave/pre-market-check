import { useEffect, useRef, useState } from 'react'
import { Icon } from '../../../shared/ui/Icon'
import { formatRoute, type Route } from '../../lib/route'

interface Props {
  route: Route
  /** How many things wait for a person, or null until the server has said. */
  waiting: number | null
  /** "Runs by itself · next 07:00 before London", or "No schedule yet". */
  status: string
}

const current = (on: boolean) => (on ? ('page' as const) : undefined)

/** One menu for the desk: what waits for a person, the board and the system, with whether the system runs by itself. Closes on Escape, on a click away and on a choice. */
export function DeskMenu({ route, waiting, status }: Props) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (!open) return
    const away = (event: Event) => {
      if (event instanceof KeyboardEvent) {
        if (event.key !== 'Escape') return
        setOpen(false)
        button.current?.focus()
      } else if (!box.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('keydown', away)
    document.addEventListener('pointerdown', away)
    return () => {
      document.removeEventListener('keydown', away)
      document.removeEventListener('pointerdown', away)
    }
  }, [open])
  const link = (view: 'today' | 'board' | 'system', text: string) => (
    <li><a href={formatRoute({ view })} aria-current={current(route.view === view)} onClick={() => setOpen(false)}>{text}</a></li>
  )
  return (
    <div className="desk-menu" ref={box}>
      <button type="button" className="btn btn-ghost btn-sm" ref={button} aria-expanded={open} aria-controls="desk-pop" onClick={() => setOpen(!open)}>
        <Icon name="person" />Desk{waiting ? <span className="desk-count" aria-label={`, ${waiting} waiting`}>{waiting}</span> : null}
      </button>
      {open && (
        <nav className="desk-pop" id="desk-pop" aria-label="Desk">
          <ul>
            {link('today', `Waiting for you${waiting === null ? '' : ` · ${waiting}`}`)}
            {link('board', 'The board')}
            {link('system', 'The system')}
          </ul>
          <p className="desk-status">{status}</p>
        </nav>
      )}
    </div>
  )
}
