import type { History, HistoryRow } from '../types'

// What GET /history answers, key for key as the server sends it (the recorded answers of the real server hold the same keys). Nothing here ships.

/** The rows the history holds in the sample, and how many of them a page shows. */
export const KEPT_ROWS = 60
export const ROWS_A_PAGE = 25

/** The twelve tables, in the schema's order, with how many rows each holds: they add up to the rows the history holds. */
const TABLES: [string, number][] = [
  ['read_receipts', 20], ['runs', 4], ['flags', 6], ['drafts', 5], ['decisions', 6], ['agent_runs', 2],
  ['agent_steps', 7], ['desk_log', 5], ['open_issues', 1], ['feedback_cases', 0], ['skill_versions', 2], ['limit_changes', 2],
]

/** What each table records, as the server says it in one line: never a value of the client's files, never the text of a note. */
const WHAT: Record<string, string> = {
  read_receipts: 'receipt of feedback/notes/practice.json, 2 notes',
  decisions: 'Ana Ruiz approved the draft for Broker',
  desk_log: 'Tom Baker was refused: Only AOMC analyst may approve or reject a draft.',
}
const PLAIN_LINE = 'a row of this table was added'

const rowAt = (seq: number): HistoryRow => {
  const [table = 'runs'] = TABLES[seq % TABLES.length] ?? []
  const minute = String(seq % 60).padStart(2, '0')
  return { seq, table, at: `2026-11-04T07:${minute}:00Z`, source: `runs/practice/${table}.json`, what: WHAT[table] ?? PLAIN_LINE }
}

/** The rows of one page, newest first, of a history that holds `rows` rows. */
export const rowsOnPage = (page: number, rows: number = KEPT_ROWS): HistoryRow[] => {
  const newest = rows - ROWS_A_PAGE * (page - 1)
  return Array.from({ length: Math.max(0, Math.min(ROWS_A_PAGE, newest)) }, (_, at) => rowAt(newest - at))
}

/** The history as the server describes it: intact, sixty rows in twelve tables, three pages of them, and two sealed files. */
export const aHistory = (history: Partial<History> = {}): History => ({
  where: 'history',
  intact: true,
  sentence: 'History intact: 60 rows.',
  rows: KEPT_ROWS,
  tables: TABLES.map(([table, rows]) => ({ table, rows })),
  latest: rowsOnPage(1),
  page: 1,
  pages: 3,
  sealed: { files: 2, last_seq: 50 },
  problems: [],
  ...history,
})

/** A history that cannot be opened: every part that needs it is null, and the reason is in `problems`. */
export const aHistoryNotOpened = (reason: string): History => aHistory({
  intact: null,
  sentence: null,
  rows: null,
  tables: null,
  latest: null,
  page: 1,
  pages: 1,
  sealed: null,
  problems: [{ part: 'history', sentence: reason }],
})

/** A history there is none of yet: the server says so, and every table is read and holds 0. */
export const aHistoryNotBegun = (): History => aHistory({
  intact: null,
  sentence: 'There is no history yet.',
  rows: 0,
  tables: TABLES.map(([table]) => ({ table, rows: 0 })),
  latest: [],
  page: 1,
  pages: 1,
  sealed: null,
})

/** A history that holds this many rows, shown on this page: its pages are the server's count of them. */
export const aHistoryOf = (rows: number, page = 1): History => aHistory({
  sentence: `History intact: ${rows} rows.`,
  rows,
  latest: rowsOnPage(page, rows),
  page,
  pages: Math.max(1, Math.ceil(rows / ROWS_A_PAGE)),
})

/** The page a request for the history asks for: the first when it names none. */
export const pageAsked = (url: string): number => {
  const [, query] = url.split('?')
  const page = new URLSearchParams(query).get('page')
  return page === null ? 1 : Number(page)
}

