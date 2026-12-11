import type { DecideDraft } from '../../api/morning'

/** Where a draft stands, in words. A draft whose text changed after it was decided is waiting again, and says why. */
export const DRAFT_STATE_WORDS: Record<DecideDraft['state'], string> = {
  waiting: 'Waiting for a person',
  changed: 'Text changed since it was decided',
  approved: 'Approved',
  rejected: 'Rejected',
}
