import { CHAPTERS, SETUP } from '../../chapters/content'
import { chapterStart, formatRoute, navigate, type Route } from '../../lib/route'
import { Rail as SharedRail } from '../../../shared/components/Rail'
import { ThemeToggle } from '../../../shared/components/ThemeToggle'
import { readTheme } from '../../../shared/lib/theme'
import { Connection } from './Controls'

interface Props {
  route: Route
}

const ALL = [SETUP, ...CHAPTERS]

/**
 * The way round the morning: Step 0 and the eight chapters. In a narrow window the list becomes one compact picker above the content.
 * What waits for a person, the board and the system are in the desk menu of the top bar.
 */
export function PracticeRail({ route }: Props) {
  const here = route.view === 'chapter' ? route.chapter : null
  const entries = ALL.map((c) => ({ key: String(c.n), n: c.n, name: c.name, href: formatRoute(chapterStart(c.n)), current: here === c.n }))
  return (
    <SharedRail
      label="The workshop"
      listLabel="The morning"
      groups={[{ label: 'The morning', entries }]}
      picker={(
        <label className="rail-picker">
          <span className="sr-only">Chapter</span>
          <select className="select" value={here === null ? '' : String(here)} onChange={(e) => navigate(chapterStart(Number(e.target.value)))}>
            {here === null && <option value="" disabled>The morning</option>}
            {ALL.map((c) => <option key={c.n} value={c.n}>{c.n === 0 ? c.name : `${c.n}. ${c.name}`}</option>)}
          </select>
        </label>
      )}
      foot={<><Connection /><ThemeToggle read={readTheme} keep /></>}
    />
  )
}
