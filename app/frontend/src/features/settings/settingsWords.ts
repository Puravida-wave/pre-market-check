import { APPROVE_DRAFTS, DECIDE_HOLD_OR_TRADE } from '@shared/lib/permissions'
import { keyedTexts } from '../../lib/rowKeys'

/** What each permission of a role lets a person do, in words. A permission the page has no words for is shown as the server sent it. */
const MAY: Record<string, string> = {
  [APPROVE_DRAFTS]: 'approve or reject a draft',
  [DECIDE_HOLD_OR_TRADE]: 'decide hold or trade',
}

/** What a role may do, as the server lists it, in words; a role that may nothing says so. */
export const mayWords = (may: readonly string[]): string => (
  may.length === 0 ? 'Nothing here' : keyedTexts(may.map((permission) => MAY[permission] ?? permission)).map(({ text }) => text).join(', ')
)

/** What holds a wall of the harness, in words. A holder the page has no words for is shown as the server sent it. */
const HELD_BY: Record<string, string> = {
  hook: 'a hook',
  rule: 'a deny rule',
  setting: 'a setting',
  code: 'code',
}

export const heldByWords = (heldBy: readonly string[]): string => (
  heldBy.length === 0 ? 'Nothing is named as holding it.' : `Held by ${heldBy.map((holder) => HELD_BY[holder] ?? holder).join(' and ')}.`
)
