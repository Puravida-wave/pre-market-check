import type { StartPlace } from '../../../shared/api/start'
import { chapterOf } from '../../chapters/content'
import { Icon } from '../../../shared/ui/Icon'
import { StartLink } from '../../../shared/components/StartLink'
import { TopBar as SharedTopBar } from '../../../shared/components/TopBar'
import type { Route } from '../../lib/route'
import { DeskMenu } from './DeskMenu'
import { ResetButton } from './ResetButton'
import { SideToggles } from './SideToggles'

interface Props {
  route: Route
  /** The places that are running, or null until the server has said: the link back to the start page is drawn when there are two. */
  places?: StartPlace[] | null
  /** Practice morning · Wednesday 4 November 2026 · from the sample data */
  subtitle: string
  /** "Runs by itself · next 07:00 before London", or "No schedule yet". */
  status: string
  /** The clock of the morning and what it means: "07:45 · London opens in 15 min". Empty before the morning starts, at the set up: then there is no pill. */
  clock: string
  /** How many things wait for a person, or null until the server has said. */
  waiting: number | null
  onFiles: () => void
  onControls: () => void
}

const CLOCK_LABEL = 'The clock of the morning'

/** A page has an info column where Claude Code, the agents or the judge do the task. */
function hasInfo(route: Route): boolean {
  if (route.view !== 'chapter') return false
  const task = chapterOf(route.chapter).tasks[route.task - 1]
  return Boolean(task?.ask || task?.live)
}

/**
 * The name, which morning this is, the clock of the morning, and on the right the two sides of the page, the desk, the controls, the files and Reset.
 * It stays one row: on a narrow window the line that names the morning is cut short, and says all of it on hover.
 */
export function PracticeBar({ route, places = null, subtitle, status, clock, waiting, onFiles, onControls }: Props) {
  return (
    <SharedTopBar brand="Pre-market agent" heading subtitle={subtitle} pill={clock ? { text: clock, label: CLOCK_LABEL } : undefined}>
      <StartLink places={places} />
      <SideToggles info={hasInfo(route)} />
      <DeskMenu route={route} waiting={waiting} status={status} />
      <button type="button" className="btn btn-ghost btn-sm" onClick={onControls}><Icon name="lock" />Your controls</button>
      <button type="button" className="btn btn-ghost btn-sm" onClick={onFiles}><Icon name="table" />Files</button>
      <ResetButton />
    </SharedTopBar>
  )
}
