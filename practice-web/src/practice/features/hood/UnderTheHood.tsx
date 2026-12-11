import { useState } from 'react'
import { api } from '../../../shared/api'
import { Skeleton, Disclosure } from '../../../shared/ui/ui'
import type { Facts } from '../../happened/types'
import { useAsync } from '../../../shared/hooks/useAsync'
import { piecesFor, type Piece } from './pieces'
import { windowOf, type Row } from './window'

function Code({ title, rows }: { title: string; rows: Row[] }) {
  return (
    <ol className="hood-code" aria-label={title}>
      {rows.map((r, i) => (r.gap ? <li key={i} className="hood-gap" aria-hidden="true">…</li> : (
        <li key={i} data-hit={r.hit || undefined} aria-current={r.hit ? 'true' : undefined}>
          <span className="hood-n num">{r.n}</span>
          <span className="hood-text">{r.text === '' ? ' ' : r.text}</span>
        </li>
      )))}
    </ol>
  )
}

/** A file of the system, read through the server's read only source endpoint. Where the server does not hand it out, it says so. */
function SourcePiece({ piece }: { piece: Piece & { path: string } }) {
  const source = useAsync(() => api.source(piece.path), [piece.path])
  if (source.status === 'error') return <p className="hood-none">Not available yet.</p>
  if (!source.data) return <Skeleton lines={4} height={14} />
  return <Code title={`${piece.path}, the lines that matter`} rows={windowOf(source.data.lines, piece.mark ?? null)} />
}

function PieceView({ piece }: { piece: Piece }) {
  return (
    <section className="hood-piece" aria-label={piece.title}>
      <h3 className="hood-title">{piece.title}{piece.path && <span className="mono hood-path">{piece.path}</span>}</h3>
      <p className="hood-caption">{piece.caption}</p>
      {piece.path ? <SourcePiece piece={{ ...piece, path: piece.path }} /> : piece.lines?.length ? <Code title={piece.title} rows={piece.lines.map((text, i) => ({ n: i + 1, text, hit: false }))} /> : <p className="hood-none">Nothing to show until the system has run.</p>}
    </section>
  )
}

/**
 * The real piece of the system a chapter is about, read only, with the lines that matter marked and a line of plain words on what to look at.
 * Closed until a person opens it, and nothing is read from the server before that.
 */
export function UnderTheHood({ chapter, facts }: { chapter: number; facts: Facts }) {
  const [open, setOpen] = useState(false)
  const pieces = piecesFor(chapter, facts)
  if (!pieces.length) return null
  return (
    <Disclosure title="Under the hood" open={open} onToggle={setOpen}>
      <div className="hood">{pieces.map((p) => <PieceView key={p.id} piece={p} />)}</div>
    </Disclosure>
  )
}
