/** The one file of the practice morning the workshop lets a person change. */
export const PRACTICE_FILE = 'borrow_check.csv'

/** A column's name as people read it: the part after the last dot, such as ApprovedBorrowDollars. */
export const shortName = (h: string) => (h.includes('.') ? h.slice(h.lastIndexOf('.') + 1) : h)
