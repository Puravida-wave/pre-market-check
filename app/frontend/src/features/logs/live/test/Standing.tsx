import { PanelsProvider } from '../../../../app/layout/panels'
import { OnScreen } from '../../../../test/OnScreen'
import { FileViewerProvider } from '../../../file/FileViewer'
import { LiveLog } from '../LiveLog'
import { Shown } from './Shown'

/** The live log alone, on Today, in the page frame's providers and with its panels' state (`Shown` reads them): what a test of the log stands it on. */
export function Standing() {
  return (
    <OnScreen>
      <PanelsProvider>
        <FileViewerProvider>
          <LiveLog />
          <Shown />
        </FileViewerProvider>
      </PanelsProvider>
    </OnScreen>
  )
}
