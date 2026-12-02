import { useRef, useSyncExternalStore } from 'react'

export interface Store<T> {
  get(): T
  set(next: T | ((state: T) => T)): void
  patch(partial: Partial<T>): void
  subscribe(listener: () => void): () => void
}

/** A very small store. State is replaced, never changed in place, so a selector can tell what moved. */
export function createStore<T>(initial: T): Store<T> {
  let state = initial
  const listeners = new Set<() => void>()
  const store: Store<T> = {
    get: () => state,
    set(next) {
      const value = typeof next === 'function' ? (next as (s: T) => T)(state) : next
      if (Object.is(value, state)) return
      state = value
      listeners.forEach((l) => l())
    },
    patch(partial) {
      store.set({ ...state, ...partial })
    },
    subscribe(listener) {
      listeners.add(listener)
      return () => listeners.delete(listener)
    },
  }
  return store
}

/** Read a slice of a store. The component re-renders only when the slice changes. */
export function useStore<T, S>(store: Store<T>, selector: (state: T) => S, isEqual: (a: S, b: S) => boolean = Object.is): S {
  const cache = useRef<{ state: T; value: S } | null>(null)
  const getSnapshot = (): S => {
    const state = store.get()
    const hit = cache.current
    if (hit && hit.state === state) return hit.value
    const value = selector(state)
    if (hit && isEqual(hit.value, value)) {
      cache.current = { state, value: hit.value }
      return hit.value
    }
    cache.current = { state, value }
    return value
  }
  return useSyncExternalStore(store.subscribe, getSnapshot, getSnapshot)
}
