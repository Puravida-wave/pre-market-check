// Times are UTC with a Z. Numbers are plain and grouped. Nothing here uses the computer's time zone.
import type { ActivityEvent } from '../api/types'

const NUMBER = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 2 })

export function num(value: number | null | undefined): string {
  return value === null || value === undefined || Number.isNaN(value) ? '' : NUMBER.format(value)
}

/** A time the server sent as a moment, read as UTC when it carries no zone. Null when it is not a time. */
export function parseUtc(iso: string): Date | null {
  if (!iso) return null
  const hasZone = /(?:Z|[+-]\d\d:?\d\d)$/i.test(iso)
  const d = new Date(hasZone ? iso : /^\d{4}-\d\d-\d\dT/.test(iso) ? iso + 'Z' : iso)
  return Number.isNaN(d.getTime()) ? null : d
}

const pad = (n: number) => String(n).padStart(2, '0')

/** 07:22:40Z */
export function timeUtc(iso: string | null | undefined): string {
  const d = parseUtc(iso ?? '')
  return d ? `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())}Z` : ''
}

/** 2026-11-04 */
export function dateUtc(iso: string | null | undefined): string {
  const d = parseUtc(iso ?? '')
  return d ? `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}` : ''
}

/** 2026-11-04 07:22:40Z */
export function formatUtc(iso: string | null | undefined): string {
  const d = parseUtc(iso ?? '')
  return d ? `${dateUtc(iso)} ${timeUtc(iso)}` : ''
}

/**
 * A whole number of five digits or more, with its thousands marked: 42000000 is 42,000,000. A number that is part of a name, such as
 * RI-000783 or CHG-20261104-0003, a number with a leading zero, a price and a date are left alone.
 */
export function bigNumbers(text: string): string {
  return text.replace(/(?<![A-Za-z0-9_.-])[1-9]\d{4,}(?![A-Za-z0-9_-])/g, (n) => NUMBER.format(Number(n)))
}

export function durationText(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds)) return ''
  const s = Math.round(seconds)
  if (s < 60) return `${s} s`
  const m = Math.floor(s / 60)
  return `${m} min ${pad(s % 60)} s`
}

export function shortSha(sha: string | null | undefined): string {
  return (sha ?? '').slice(0, 12)
}

/**
 * The first sentence of a longer text, and whether there is more. A sentence ends at a full stop that is followed by a space
 * or a line break. One with no full stop in reach is cut at a word, so a row never grows without end.
 */
export function firstSentence(text: string | null | undefined, max = 150): { head: string; more: boolean } {
  const flat = (text ?? '').replace(/\s+/g, ' ').trim()
  if (!flat) return { head: '', more: false }
  // A sentence this short ("Blocked.") says nothing alone, so the next one comes with it.
  let end = 0
  for (let i = 0; i < 2; i++) {
    // A full stop after one capital letter is an initial ("J.P. Morgan"), not the end of a sentence.
    const stop = /(?<![\s.:(][A-Z])[.!?](?=\s|$)/.exec(flat.slice(end))
    end = stop ? end + stop.index + 1 : flat.length
    if (end >= 16 || end >= flat.length) break
  }
  let head = flat.slice(0, end)
  let cut = end < flat.length
  if (head.length > max) {
    const space = head.lastIndexOf(' ', max)
    head = head.slice(0, space > max * 0.5 ? space : max).trimEnd() + '\u2026'
    cut = true
  }
  return { head, more: cut }
}

const WEEKDAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

/** Wednesday 4 November 2026, from 2026-11-04. Empty when it is not a date. */
export function longDate(isoDate: string | null | undefined): string {
  const d = parseUtc(`${(isoDate ?? '').slice(0, 10)}T00:00:00Z`)
  return d && isoDate ? `${WEEKDAYS[d.getUTCDay()]} ${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}` : ''
}

/** The label of a role from the desk's roles, as the server sends them. A role the desk does not list is said as the record has it. */
export const roleWords = (role: string, roles: Record<string, { label: string }> | null | undefined): string => (role ? roles?.[role]?.label ?? role : '')

/** "Ana Ruiz, AOMC analyst, 07:54": who decided, in the role they had saved, and when in the time of the story. A part the record does not have is left out. */
export const decidedBy = (by: string, role = '', storyAt = ''): string => [by, role, storyAt].filter(Boolean).join(', ')

/** " at 07:54" for the time of the story a record carries, and nothing for a record that has none. The real time stays in the record. */
export const atStory = (storyAt: string | null | undefined): string => (storyAt ? ` at ${storyAt}` : '')

/** "1 finding", "2 findings". */
export const plural = (n: number, one: string, many = `${one}s`): string => `${n} ${n === 1 ? one : many}`

/** "a", "a and b", "a, b and c". No comma before the last "and". */
export function joinNatural(parts: string[]): string {
  if (parts.length < 2) return parts.join('')
  return `${parts.slice(0, -1).join(', ')} and ${parts[parts.length - 1]}`
}

/** Who the server names for the stop check's own lines: not a tool the agent used, but the check that holds a run until its findings are finished. */
const STOP_CHECK = 'stop check'

export const isStopCheck = (e: Pick<ActivityEvent, 'actor'>): boolean => e.actor === STOP_CHECK

const marked = (e: Pick<ActivityEvent, 'blocked' | 'kind'>): boolean => e.blocked || e.kind === 'blocked'

/** A call the guard (or the desk's own rule) stopped: the hook marked it, or its kind says so. The stop check holding a run is not a call: see `isHeld`. */
export const isBlocked = (e: Pick<ActivityEvent, 'actor' | 'blocked' | 'kind'>): boolean => marked(e) && !isStopCheck(e)

/** The stop check held the run, because its findings or its number check were unfinished. */
export const isHeld = (e: Pick<ActivityEvent, 'actor' | 'blocked' | 'kind'>): boolean => marked(e) && isStopCheck(e)

/** Who a row of the feed names: the stop check in sentence case, everyone else as the server says. */
export const actorLabel = (actor: string): string => (actor === STOP_CHECK ? capital(actor) : actor)

/** The first letter in capitals: "missing evidence" becomes "Missing evidence". */
export const capital = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1)
