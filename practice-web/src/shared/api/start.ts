import { fields, wordOf, type Reader } from './read'

export type PlaceId = 'practice' | 'app'
export type PlaceMode = 'sandbox' | 'real'

/** One place the person may work in, as `GET /api/start` lists the ones that are running. `mode` is said by the App only. */
export interface StartPlace {
  id: PlaceId
  title: string
  /** The one sentence the server gives for the place. */
  sentence: string
  url: string
  mode: PlaceMode | null
}

const readPlace: Reader<StartPlace> = (value, where) => {
  const f = fields(value, where)
  return { id: f.one('id', wordOf('practice', 'app')), title: f.text('title'), sentence: f.text('sentence'), url: f.text('url'), mode: f.oneOrNull('mode', wordOf('sandbox', 'real')) }
}

/** `GET /api/start`: the places that are running, in the order the server gives them. It needs no token and changes nothing. */
export const readStartPlaces = (value: unknown): StartPlace[] => fields(value, 'the places to start in').list('places', readPlace)

/** Whether there is something to choose: one place means there is nothing to choose, and that place opens at once. */
export const hasChoice = (places: StartPlace[] | null): places is StartPlace[] => places !== null && places.length > 1

/** The start page is the App's first address: the App's address without the screen after the `#`. Null when the App is not running. */
export function startAddress(places: StartPlace[], base: string): string | null {
  const app = places.find((place) => place.id === 'app')
  if (!app) return null
  const address = new URL(app.url, base)
  address.hash = ''
  address.search = ''
  return address.href
}
