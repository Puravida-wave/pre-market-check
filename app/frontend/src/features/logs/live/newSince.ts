import type { Entry } from '../../../api/live'
import { next } from '../../../lib/counting'

/**
 * The entries that came after the one with this id. When the entry is no longer held, the page dropped it as one of the oldest, so every entry held
 * came after it.
 */
export const newSince = (entries: readonly Entry[], id: string): Entry[] => entries.slice(next(entries.findIndex((entry) => entry.id === id)))
