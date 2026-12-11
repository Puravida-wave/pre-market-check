import { useState } from 'react'
import { usePanels } from '../../../app/layout/panels'
import { hrefOf } from '../../../lib/hash'
import { LiveLog } from '../live/LiveLog'
import './dock.css'

/** The width from which the sidebar starts open: narrower than this, the screen has the room. */
export const WIDE_FROM = 1280

/**
 * The Logs sidebar of Today: docked on the right edge of the window beside the page, from under the bar to the foot, sticking there while the
 * page scrolls, and holding the live log, which scrolls its lines on its own. One plain button (named for what it does next, as no menu or fold is on
 * the page) collapses it to a narrow rail and opens it again; it starts open from 1280 px wide and collapsed below, and a collapsed sidebar reads
 * nothing. The state is the sidebar's own, kept while the screen is open. With the Terminal open it stands shorter, to end where the Terminal begins.
 */
export function LogsDock() {
  const [open, setOpen] = useState(() => window.innerWidth >= WIDE_FROM)
  const { terminal } = usePanels()
  return (
    <aside className="dx-dock" aria-label="Logs of the day" data-open={open} data-terminal={terminal === 'open' || undefined}>
      <header className="dx-dock-head">
        <h2>Logs</h2>
        <button
          type="button"
          className="dx-dock-toggle"
          aria-label={open ? 'Hide the logs' : 'Show the logs'}
          onClick={() => setOpen(!open)}
        >
          <span aria-hidden="true">{open ? '›' : '‹'}</span>
        </button>
      </header>
      {open && (
        <>
          <LiveLog />
          <a className="dx-dock-open" href={hrefOf('logs')}>Open the logs →</a>
        </>
      )}
    </aside>
  )
}
