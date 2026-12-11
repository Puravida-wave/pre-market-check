/** How often the desk asks for the day's version, to see that something changed (contract: "every few seconds"). */
export const WATCH_MS = 3000

/** How often a read is repeated while a run works (contract: Run and Logs, "every 2 seconds"). */
export const FOLLOW_MS = 2000

/** How often the processes are read while one runs (contract: Processes, "every second"), and how often when none does ("every 10 seconds"). */
export const PROCESS_FOLLOW_MS = 1000
export const PROCESS_IDLE_MS = 10_000

/** What an interval function is given of a query: the answer it holds. */
interface Held<Data> {
  state: { data: Data | undefined }
}

/**
 * The `refetchInterval` of a read that follows a run: every `ms` while the answer it holds says the run is on, and not at all otherwise (before the first
 * answer, and once the run has ended). The next read starts when the last one ended, so readings never pile up, and a hidden tab reads nothing:
 * TanStack Query pauses an interval while the tab is hidden.
 */
export function whileOn<Data>(on: (data: Data) => boolean, ms: number = FOLLOW_MS): (query: Held<Data>) => number | false {
  return (query) => (query.state.data !== undefined && on(query.state.data) ? ms : false)
}
