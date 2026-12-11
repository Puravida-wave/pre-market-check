/** A list in pages: never without a page, so the first is always there to show. */
export type Pages<T> = [T[], ...T[][]]

/**
 * A list cut into pages of `size` rows, in its order: the last page holds what is left. Nothing is counted but the rows of each page, so a page is
 * never longer than `size`. An empty list is one empty page.
 */
export function pagesOf<T>(rows: readonly T[], size: number): Pages<T> {
  const first: T[] = []
  const pages: Pages<T> = [first]
  let page = first
  for (const row of rows) {
    if (page.length === size) {
      page = []
      pages.push(page)
    }
    page.push(row)
  }
  return pages
}
