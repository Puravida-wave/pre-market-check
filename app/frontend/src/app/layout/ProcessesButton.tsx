import { runningIn, useProcesses } from '../../api/processes'
import { usePanels } from './panels'

/**
 * The button that opens the processes the App started, over any screen, with how many run now: a person sees that something runs. It stands in the run
 * strip of the Engine room, and in the bar of the desk, where there is no strip. Each screen has the one, and it is pressed while its panel is open: a
 * second press closes the panel.
 */
export function ProcessesButton({ className }: { className: string }) {
  const { processes: shown, openProcesses, closeProcesses } = usePanels()
  const processes = useProcesses()
  const running = processes.data === undefined ? 0 : runningIn(processes.data)
  return (
    <button type="button" className={className} aria-pressed={shown !== null} onClick={shown === null ? () => openProcesses() : closeProcesses}>
      Processes
      {running > 0 && (
        <>
          {' '}
          <span className="dx-strip-count" aria-label={`${running} running`}>{running}</span>
        </>
      )}
    </button>
  )
}
