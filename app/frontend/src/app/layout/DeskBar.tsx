import { useRef } from 'react'
import { useMeta } from '../../api/meta'
import { WhoButton } from '../../features/who/WhoButton'
import type { Screen } from '../screens'
import { BarDate } from './BarDate'
import { ModeBadge } from './ModeBadge'
import { RunStrip } from './RunStrip'
import { ProcessesButton } from './ProcessesButton'
import { RoomButton } from './RoomButton'
import { Tabs } from './Tabs'
import { useBarHeight } from './useBarHeight'
import { useScreen } from './useScreen'

/**
 * The frame's top: the dark bar (the name, the mode as a badge, the tabs of one row, the day's date, who you are) and, in the Engine room, the strip under
 * it that says where the run stands. The row of tabs is the desk's three or the Engine room's five, by the screen on view, and one plain button on the
 * right switches it; the desk's bar also holds the Processes button, because the desk has no strip. Old data (the page lost the server) tints the bar,
 * and the bar's tint follows the mode, so that Sandbox cannot be mistaken for the real record. The name is not a heading: each screen holds the page's
 * one heading.
 */
export function DeskBar({ screens, old }: { screens: readonly Screen[]; old: boolean }) {
  const frame = useRef<HTMLElement>(null)
  const mode = useMeta().data?.mode
  const { room } = useScreen()
  useBarHeight(frame)
  return (
    <header ref={frame} className="dx-top" data-old={old || undefined}>
      <div className="dx-bar" data-mode={mode}>
        <p className="dx-brand">Pre-market checks</p>
        <ModeBadge mode={mode} old={old} />
        <Tabs screens={screens.filter((screen) => screen.room === room)} />
        <div className="dx-bar-end">
          {room === 'desk' && <ProcessesButton className="dx-bar-btn" />}
          <RoomButton screens={screens} room={room} />
          <BarDate />
          <WhoButton />
        </div>
      </div>
      {room === 'engine' && <RunStrip />}
    </header>
  )
}
