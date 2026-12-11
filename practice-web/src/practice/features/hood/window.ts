/** One row of a piece of code on the screen: a line with its number, whether it is marked, or the gap where lines were left out. */
export type Row = { gap: true } | { gap?: false; n: number; text: string; hit: boolean }

const CONTEXT = 2       // lines kept around each marked line
const LONGEST = 40      // rows shown at most, so a long file stays a glance
const WITHOUT_MARKS = 14 // when nothing is marked, the top of the file

/** The lines worth showing: each marked line with two either side, the stretches between them folded to a gap. Without a mark, the top of the file. */
export function windowOf(lines: string[], mark: RegExp | null): Row[] {
  const hits = new Set(mark ? lines.flatMap((text, i) => (mark.test(text) ? [i] : [])) : [])
  if (!hits.size) return lines.slice(0, WITHOUT_MARKS).map((text, i) => ({ n: i + 1, text, hit: false }))
  const keep = new Set<number>()
  hits.forEach((i) => { for (let j = Math.max(0, i - CONTEXT); j <= Math.min(lines.length - 1, i + CONTEXT); j += 1) keep.add(j) })
  const rows: Row[] = []
  let last = -1
  for (const i of [...keep].sort((a, b) => a - b)) {
    if (rows.length >= LONGEST) break
    if (last !== -1 && i > last + 1) rows.push({ gap: true })
    rows.push({ n: i + 1, text: lines[i]!, hit: hits.has(i) })
    last = i
  }
  return rows
}
