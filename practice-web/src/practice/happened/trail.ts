import type { ActivityEvent, ActivityKind, Finding } from '../../shared/api/types'
import { actorLabel, firstSentence, isBlocked, isHeld, timeUtc } from '../../shared/lib/format'
import { scrubPaths } from '../../shared/lib/paths'
import { londonFinding } from './chapter6'
import { isTodo, type Facts, type Happened } from './types'

/** One call the agent made that touched a file the finding cites: who made it, what, when, and whether the guard stopped it. */
export interface TrailStep {
  seq: number
  at: string
  who: string
  word: string
  text: string
  blocked: boolean
}

const WORD: Record<ActivityKind, string> = {
  command: 'Ran', read: 'Read', search: 'Searched', write: 'Wrote', delegate: 'Handed on', blocked: 'Blocked', say: 'Said', decision: 'Decided', start: 'Started', finish: 'Finished',
}

const TRAIL_LENGTH = 12

const baseName = (file: string): string => file.split('/').pop() ?? file

/** The files a finding cites, by name: its own citations, and the `(file.csv:2)` its facts end with. */
function citedBy(finding: Finding | undefined): string[] {
  if (!finding) return []
  const named = (finding.facts ?? []).flatMap((fact) => [...fact.matchAll(/\(([\w.-]+\.\w+):\d+\)/g)].map((m) => m[1]!))
  return [...(finding.citations ?? []).map((c) => c.file), ...named].map(baseName)
}

/** The calls of the day's activity that touched any of these files, in the order they were made. A call the guard stopped is marked, and kept. */
export function trailOf(events: ActivityEvent[], day: string, files: string[]): TrailStep[] {
  const names = [...new Set(files.map(baseName))]
  if (!names.length) return []
  return events
    .filter((e) => e.scenario === day && names.some((name) => e.text.includes(name) || (e.detail ?? '').includes(name)))
    .slice(-TRAIL_LENGTH)
    .map((e) => ({ seq: e.seq, at: timeUtc(e.ts), who: actorLabel(e.actor), word: isBlocked(e) ? 'Blocked' : isHeld(e) ? 'Held' : WORD[e.kind], text: firstSentence(scrubPaths(e.text), 110).head, blocked: isBlocked(e) || isHeld(e) }))
}

/** The trail for the task on screen, when it is one that is about a finding: the flags of chapter 4 and London's finding in chapter 6. Null for the others. */
export function trailFor(chapter: number, task: number, facts: Facts, happened: Happened): TrailStep[] | null {
  if (chapter === 4 && task === 3) {
    const flagged = isTodo(happened) ? [] : happened.cards.flatMap((c) => (c.cite?.open ? [c.cite.open.file] : []))
    return trailOf(facts.activity, facts.day, [...flagged, ...(facts.run?.findings?.findings ?? []).flatMap((f) => citedBy(f))])
  }
  if (chapter === 6 && task === 1) return trailOf(facts.activity, facts.day, citedBy(londonFinding(facts.run)))
  return null
}
