import { useSyncExternalStore } from 'react'

function subscribe(listener: () => void): () => void {
  window.addEventListener('hashchange', listener)
  return () => window.removeEventListener('hashchange', listener)
}

/**
 * A hook that reads the address of the page (`window.location.hash`) through `read`. The hook gives the same object for the same address,
 * so that a screen is not drawn again for nothing, and `read` is asked once for each address. Make it once, at the top of a file: `export const useRoute = hashReader(parseHash)`.
 */
export function hashReader<T>(read: (hash: string) => T): () => T {
  let last: { hash: string; value: T } | null = null
  const snapshot = (): T => {
    const hash = window.location.hash
    if (last === null || last.hash !== hash) last = { hash, value: read(hash) }
    return last.value
  }
  return () => useSyncExternalStore(subscribe, snapshot, snapshot)
}
