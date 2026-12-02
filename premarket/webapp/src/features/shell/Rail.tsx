import { CHAPTERS, SETUP } from '../../chapters/content'
import { chapterStart, formatRoute, navigate, type Route } from '../../lib/route'
import { Connection, ThemeToggle } from './Controls'

interface Props {
  route: Route
}

const current = (on: boolean) => (on ? ('page' as const) : undefined)
const ALL = [SETUP, ...CHAPTERS]

/**
 * The way round the morning: Step 0 and the eight chapters. In a narrow window the list becomes one compact picker above the content.
 * What waits for a person, the board and the system are in the desk menu of the top bar.
 */
export function Rail({ route }: Props) {
  const here = route.view === 'chapter' ? route.chapter : null
  return (
    <aside className="rail" aria-label="The workshop">
      <nav aria-label="The morning">
        <p className="rail-label">The morning</p>
        <ol className="rail-list">
          {ALL.map((c) => (
            <li key={c.n}>
              <a href={formatRoute(chapterStart(c.n))} aria-current={current(here === c.n)} className="rail-link">
                <span className="rail-n" aria-hidden="true">{c.n}</span>
                <span>{c.name}</span>
              </a>
            </li>
          ))}
        </ol>
        <label className="rail-picker">
          <span className="sr-only">Chapter</span>
          <select className="select" value={here === null ? '' : String(here)} onChange={(e) => navigate(chapterStart(Number(e.target.value)))}>
            {here === null && <option value="" disabled>The morning</option>}
            {ALL.map((c) => <option key={c.n} value={c.n}>{c.n === 0 ? c.name : `${c.n}. ${c.name}`}</option>)}
          </select>
        </label>
      </nav>
      <div className="rail-foot">
        <Connection />
        <ThemeToggle />
      </div>
    </aside>
  )
}
