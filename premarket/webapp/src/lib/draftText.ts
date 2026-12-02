/** A piece of a line: plain words, bold or a name of a file. */
export interface Piece {
  kind: 'text' | 'bold' | 'code'
  text: string
}

type DraftBlock =
  | { kind: 'heading'; level: number; pieces: Piece[] }
  | { kind: 'paragraph'; lines: Piece[][] }
  | { kind: 'list'; ordered: boolean; items: Piece[][] }

/** `**bold**` and `code` in one line. Anything else stays as written. */
export function piecesOf(line: string): Piece[] {
  return line
    .split(/(\*\*[^*]+\*\*|`[^`]+`)/)
    .filter((part) => part !== '')
    .map((part): Piece => (part.startsWith('**') && part.endsWith('**') && part.length > 4 ? { kind: 'bold', text: part.slice(2, -2) } : part.startsWith('`') && part.endsWith('`') && part.length > 2 ? { kind: 'code', text: part.slice(1, -1) } : { kind: 'text', text: part }))
}

const HEADING = /^(#{1,6})\s+(.*)$/
const BULLET = /^\s*[-*]\s+(.*)$/
const NUMBERED = /^\s*\d+[.)]\s+(.*)$/

/**
 * A draft's markdown as blocks to read: headings, paragraphs and lists. It is for reading only: the draft is the file's own text, and what a person
 * approves is those bytes, never what this makes of them.
 */
export function parseDraft(text: string): DraftBlock[] {
  const blocks: DraftBlock[] = []
  let paragraph: Piece[][] = []
  let list: { ordered: boolean; items: Piece[][] } | null = null
  const flush = () => {
    if (paragraph.length) blocks.push({ kind: 'paragraph', lines: paragraph })
    if (list) blocks.push({ kind: 'list', ordered: list.ordered, items: list.items })
    paragraph = []
    list = null
  }
  for (const line of text.split(/\r?\n/)) {
    const heading = HEADING.exec(line)
    const bullet = BULLET.exec(line)
    const numbered = bullet ? null : NUMBERED.exec(line)
    if (line.trim() === '') flush()
    else if (heading) {
      flush()
      blocks.push({ kind: 'heading', level: heading[1]!.length, pieces: piecesOf(heading[2]!.trim()) })
    } else if (bullet || numbered) {
      const ordered = numbered !== null
      if (paragraph.length || (list && list.ordered !== ordered)) flush()
      list ??= { ordered, items: [] }
      list.items.push(piecesOf((bullet ?? numbered)![1]!.trim()))
    } else if (list && /^\s/.test(line)) {
      // A line indented under an item goes on with that item.
      const last = list.items[list.items.length - 1]!
      last.push({ kind: 'text', text: ' ' }, ...piecesOf(line.trim()))
    } else {
      if (list) flush()
      paragraph.push(piecesOf(line.trim()))
    }
  }
  flush()
  return blocks
}
