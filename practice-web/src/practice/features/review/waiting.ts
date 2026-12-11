import type { Draft, ExplainedItem, RunState } from '../../../shared/api/types'

/** A draft waits for a person until a decision covers its current text. A decision on older text no longer counts. */
export const isWaiting = (draft: Draft): boolean => draft.decision?.standing !== 'current'

export const waitingDrafts = (drafts: Draft[]): Draft[] => drafts.filter(isWaiting)

/** An explanation waits for a person until a decision covers it as it reads now. A decision on an older explanation no longer counts. */
export const isPending = (item: ExplainedItem): boolean => !item.confirmation?.current

/**
 * Changes whenever a person decides a draft or confirms an explanation, and whenever the files change what waits: so the count of what waits can
 * be read again when it does, from the app or from the command line.
 */
export const decisionsKey = (run: RunState | null): string =>
  [
    ...(run?.drafts ?? []).map((d) => `${d.name}:${d.decision?.standing ?? '-'}:${d.decision?.at ?? ''}`),
    ...(run?.explained ?? []).map((e) => `${e.item_id}:${e.confirmation?.current ? 'y' : 'n'}:${e.confirmation?.at ?? ''}`),
  ].join('|')
