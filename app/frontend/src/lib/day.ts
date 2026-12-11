import { useSyncExternalStore } from 'react'

const PARAMETER = 'day'

/** The day an address asks for in its query (`?day=sample_day`), or undefined when it asks for none: the server then means the day the desk opened on. */
export function dayOfAddress(search: string): string | undefined {
  const day = new URLSearchParams(search).get(PARAMETER)
  return day === null || day === '' ? undefined : day
}

const watchers = new Set<() => void>()

function watch(changed: () => void): () => void {
  watchers.add(changed)
  window.addEventListener('popstate', changed)
  return () => {
    watchers.delete(changed)
    window.removeEventListener('popstate', changed)
  }
}

const read = (): string | undefined => dayOfAddress(window.location.search)

/**
 * Shows another day. The choice is kept in the page's address (`?day=`) and nowhere else: the rest of the address, the screen after the `#` too, stays
 * as it is, and no step is added to the browser's history.
 */
export function pickDay(day: string): void {
  const address = new URL(window.location.href)
  address.searchParams.set(PARAMETER, day)
  window.history.replaceState(null, '', address)
  watchers.forEach((changed) => changed())
}

/** The day that is open: what the address asks for, now. Every screen reads its data for this day, and a part that reads it is drawn again when it changes. */
export function useDay(): string | undefined {
  return useSyncExternalStore(watch, read)
}
