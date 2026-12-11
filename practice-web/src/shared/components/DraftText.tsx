import { Fragment, useState } from 'react'
import { parseDraft, type Piece } from '../lib/draftText'
import { Button } from '../ui/ui'

function pieces(parts: Piece[]) {
  return parts.map((p, i) => (p.kind === 'bold' ? <strong key={i}>{p.text}</strong> : p.kind === 'code' ? <code key={i}>{p.text}</code> : <Fragment key={i}>{p.text}</Fragment>))
}

/**
 * A draft to read: its headings, bold words and lists drawn as such, with a button for the file as it is written. The decision covers the file's own
 * text (and its fingerprint), whichever of the two is on screen. Every piece of text goes in as a string, so nothing a draft says can run as code.
 */
export function DraftText({ text, label }: { text: string; label: string }) {
  const [raw, setRaw] = useState(false)
  return (
    <>
      <div className="exact" tabIndex={0} role="region" aria-label={label}>
        {raw ? <pre>{text}</pre> : (
          <div className="draft-text">
            {parseDraft(text).map((block, i) => {
              if (block.kind === 'heading') {
                const Tag = `h${Math.min(6, block.level + 3)}` as 'h4'
                return <Tag key={i} data-level={Math.min(3, block.level)}>{pieces(block.pieces)}</Tag>
              }
              if (block.kind === 'list') {
                const Tag = block.ordered ? 'ol' : 'ul'
                return <Tag key={i}>{block.items.map((item, j) => <li key={j}>{pieces(item)}</li>)}</Tag>
              }
              return <p key={i}>{block.lines.map((line, j) => <Fragment key={j}>{j > 0 && <br />}{pieces(line)}</Fragment>)}</p>
            })}
          </div>
        )}
      </div>
      <Button small variant="ghost" aria-pressed={raw} onClick={() => setRaw(!raw)}>{raw ? 'Show it formatted' : 'Show the file as written'}</Button>
    </>
  )
}
