import { useState, type ReactNode } from 'react'
import { next } from '../lib/counting'
import { pagesOf } from '../lib/pages'
import { PageButtons } from './PageButtons'
import './table.css'

/** The most rows a table shows at once. */
export const PAGE_SIZE = 25

interface PagedProps<T> {
  rows: readonly T[]
  size?: number
  /**
   * For a table that grows at its end while it is read: it starts on the last page and stays on it as rows are added, so the newest row is on screen,
   * until a person turns to another page. Set when the table is first drawn.
   */
  following?: boolean
  children: (page: T[]) => ReactNode
}

/**
 * A table in pages: at most 25 rows, then **Next 25**, and back to the first 25 from a later page. `children` draws one page. Nothing is folded: every
 * page is a press away, and the rows of a page are all shown. A button is offered only for a page that holds rows.
 */
export function Paged<T>({ rows, size = PAGE_SIZE, following = false, children }: PagedProps<T>) {
  const [at, setAt] = useState<number | null>(following ? null : 0)
  const pages = pagesOf(rows, size)
  const page = (at === null ? pages.at(-1) : pages[at]) ?? pages[0]
  const later = at !== null && pages[next(at)] !== undefined
  const earlier = at === null ? pages[1] !== undefined : at > 0
  return (
    <>
      {children(page)}
      <PageButtons size={size} earlier={earlier} later={later} onFirst={() => setAt(0)} onNext={() => setAt(at === null ? at : next(at))} />
    </>
  )
}
