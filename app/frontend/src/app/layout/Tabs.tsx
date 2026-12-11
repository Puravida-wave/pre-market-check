import { NavLink } from 'react-router'
import { useApprovals } from '../../api/approvals'
import type { Screen } from '../screens'

/**
 * Fetch a screen's code before it is opened, so that opening it is not slower. A fetch that fails here is for the moment the screen is really opened
 * to say.
 */
function preload({ load }: Screen): void {
  load().catch(() => undefined)
}

/**
 * One tab for each screen of the row it is given (the desk's or the Engine room's), in the route table's order, and nothing that opens a menu. To decide
 * carries the count of what waits for a person, made by the same function as the sentence that screen starts with, so the two never disagree. The tab on
 * screen says so.
 */
export function Tabs({ screens }: { screens: readonly Screen[] }) {
  const { count } = useApprovals()
  return (
    <nav className="dx-tabs" aria-label="Screens">
      <ul>
        {screens.map((screen) => (
          <li key={screen.id}>
            <NavLink to={`/${screen.id}`} onPointerEnter={() => preload(screen)} onFocus={() => preload(screen)}>
              {screen.id === 'to-decide' && count !== null ? `${screen.label} · ${count}` : screen.label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  )
}
