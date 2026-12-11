import { useRef } from 'react'
import { Outlet, useNavigation } from 'react-router'
import { useMeta, useOpenDay } from '../../api/meta'
import { useServerWatch } from '../../api/watch'
import { FileViewerProvider } from '../../features/file/FileViewer'
import { ProcessesPanel } from '../../features/processes/ProcessesPanel'
import { RunStepsPanel } from '../../features/run-steps/RunStepsPanel'
import { TerminalPanel } from '../../features/terminal/TerminalPanel'
import { useDay } from '../../lib/day'
import type { Screen } from '../screens'
import { DeskBar } from './DeskBar'
import { PanelsProvider } from './panels'
import { LostServer } from './LostServer'
import { Refused } from './Refused'
import { ScreenDock } from './ScreenDock'
import { ServerBack } from './ServerBack'
import { SkipButton } from './SkipButton'
import { useDocumentTitle } from './useDocumentTitle'
import { useFocusOnScreen } from './useFocusOnScreen'
import { useScreen } from './useScreen'
import './layout.css'

/**
 * The page: the bar and the strip, what the server last said (lost, back, refused), the screen the address names with what it has docked at the right
 * edge of the window, and the three panels that open over it from the strip (the Terminal at the foot, the steps of the run and the processes from the
 * right). Everything the screens read hangs under the page's watch of the server, which reads it again when the day moves; while the server is lost,
 * the page says so and marks what it shows as old.
 */
export function DeskLayout({ screens }: { screens: readonly Screen[] }) {
  const { id, label } = useScreen()
  const watch = useServerWatch({ day: useDay() })
  const main = useRef<HTMLElement>(null)
  const old = watch.lostAt !== null
  const opening = useNavigation().state === 'loading'
  useFocusOnScreen(main, id)
  const mode = useMeta().data?.mode
  const openDay = useOpenDay()
  useDocumentTitle(label, mode, openDay)
  return (
    <FileViewerProvider>
      <PanelsProvider>
        <SkipButton target={main} />
        <DeskBar screens={screens} old={old} />
        {watch.lostAt !== null && <LostServer lostAt={watch.lostAt} />}
        <ServerBack backAt={watch.backAt} />
        {watch.refusal !== null && <Refused sentence={watch.refusal} />}
        <div className="dx-frame">
          <main id="dx-main" ref={main} tabIndex={-1} className="dx-main" data-old={old || undefined} aria-busy={opening || undefined}>
            <Outlet />
          </main>
          <ScreenDock screens={screens} />
        </div>
        <TerminalPanel />
        <RunStepsPanel />
        <ProcessesPanel />
      </PanelsProvider>
    </FileViewerProvider>
  )
}
