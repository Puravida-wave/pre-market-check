import { useProcesses } from '../../../api/processes'
import type { Running } from '../../../api/live'

/**
 * The title of a process by its id: from what runs now, which names it, or else from the processes the App started (the one read the bar keeps of
 * them). A process that neither names has no title here, and the page says none.
 */
export function useTitleOf(running: readonly Running[]): (process: string) => string | null {
  const processes = useProcesses()
  return (process) => running.find((one) => one.process === process)?.title ?? processes.data?.processes.find((one) => one.id === process)?.title ?? null
}
