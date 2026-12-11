import type { MorningItem } from '../../../api/morning'

export const findItem = (items: readonly MorningItem[], itemId: string): MorningItem | undefined => items.find((item) => item.item_id === itemId)

/** "Decided by check 3, borrow": which check gave an item its state, by its number and its name as the engine has them. */
export const checkSentence = (item: Pick<MorningItem, 'check_id' | 'check'>): string => `Decided by check ${item.check_id}, ${item.check.toLowerCase()}.`
