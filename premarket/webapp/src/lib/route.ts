import { useSyncExternalStore } from 'react'
import { CHAPTER_COUNT, chapterOf, firstNowTask } from '../chapters/content'

/**
 * The address is `#/today` for what waits for a person, `#/board` for the board, `#/system` for the steps the system takes (`#/system/7` opens that step),
 * `#/3` for the third chapter
 * and `#/3/2` for its second task. `#/0` is the set up before the first chapter. A chapter without a task opens on its first Try now task.
 */
export type Route =
  | { view: 'today' }
  | { view: 'board' }
  | { view: 'system'; step?: number }
  | { view: 'chapter'; chapter: number; task: number }

/** The steps of a run, as the system view numbers them. */
const STEP_COUNT = 13

/** The start of a chapter: its first Try now task. */
export const chapterStart = (chapter: number): Route => ({ view: 'chapter', chapter, task: firstNowTask(chapterOf(chapter)) })

export const FIRST_CHAPTER: Route = chapterStart(1)

const whole = (text: string | undefined): number | null => (text !== undefined && /^\d+$/.test(text) ? Number(text) : null)

export function parseHash(hash: string): Route {
  const [first, second] = hash.replace(/^#\/?/, '').split('/')
  if (first === 'today') return { view: 'today' }
  if (first === 'board') return { view: 'board' }
  if (first === 'system') {
    const step = whole(second)
    return step !== null && step >= 1 && step <= STEP_COUNT ? { view: 'system', step } : { view: 'system' }
  }
  const chapter = whole(first)
  if (chapter === null || chapter > CHAPTER_COUNT) return FIRST_CHAPTER
  const task = whole(second)
  const count = chapterOf(chapter).tasks.length
  return task !== null && task >= 1 && task <= count ? { view: 'chapter', chapter, task } : chapterStart(chapter)
}

export function formatRoute(route: Route): string {
  if (route.view === 'chapter') return `#/${route.chapter}/${route.task}`
  return route.view === 'system' && route.step !== undefined ? `#/system/${route.step}` : `#/${route.view}`
}

export function navigate(route: Route): void {
  const next = formatRoute(route)
  if (window.location.hash !== next) window.location.hash = next
}

let lastHash: string | null = null
let lastRoute: Route = FIRST_CHAPTER

function snapshot(): Route {
  if (window.location.hash !== lastHash) {
    lastHash = window.location.hash
    lastRoute = parseHash(lastHash)
  }
  return lastRoute
}

function subscribe(listener: () => void): () => void {
  window.addEventListener('hashchange', listener)
  return () => window.removeEventListener('hashchange', listener)
}

export function useRoute(): Route {
  return useSyncExternalStore(subscribe, snapshot, snapshot)
}
