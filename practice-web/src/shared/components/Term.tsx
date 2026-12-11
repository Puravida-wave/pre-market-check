import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { entryFor, pieces, type Entry } from '../lib/glossary'

/**
 * A word with a plain-words meaning. The meaning shows when the pointer rests on the word, when the word has the keyboard focus, and when it is pressed
 * or tapped, so it never depends on a mouse. Escape puts it away. A screen reader reads the meaning after the word.
 */
export function Term({ entry, children }: { entry: Entry; children?: ReactNode }) {
  const [pinned, setPinned] = useState(false)
  const [near, setNear] = useState(false)
  const id = useId()
  const box = useRef<HTMLSpanElement>(null)
  const shown = pinned || near
  useEffect(() => {
    if (!shown) return
    const away = (event: Event) => {
      if (event instanceof KeyboardEvent ? event.key === 'Escape' : !box.current?.contains(event.target as Node)) {
        setPinned(false)
        setNear(false)
      }
    }
    document.addEventListener('keydown', away)
    document.addEventListener('pointerdown', away)
    return () => {
      document.removeEventListener('keydown', away)
      document.removeEventListener('pointerdown', away)
    }
  }, [shown])
  return (
    <span className="gloss" ref={box} onMouseEnter={() => setNear(true)} onMouseLeave={() => setNear(false)}>
      <button type="button" className="gloss-word" aria-describedby={shown ? id : undefined} aria-expanded={shown} onClick={() => setPinned(!pinned)} onFocus={() => setNear(true)} onBlur={() => setNear(false)}>
        {children ?? entry.term}
      </button>
      {shown && <span role="tooltip" id={id} className="gloss-tip"><b>{entry.term}.</b> {entry.meaning}</span>}
    </span>
  )
}

/** A text with each term it uses marked, the first time it uses it. Words between backticks are something to type, and are shown as code. */
export function Glossed({ text }: { text: string }) {
  return (
    <>
      {text.split(/`([^`]+)`/).map((part, i) => (i % 2 === 1
        ? <code key={i} className="mono">{part}</code>
        : pieces(part).map((p, j) => (typeof p === 'string' ? p : <Term key={`${i}-${j}`} entry={p.entry}>{p.text}</Term>))))}
    </>
  )
}

/** A status chip's label, with its meaning when the label is a word of the glossary. */
export function Labelled({ label, trace }: { label: string; trace?: Entry }) {
  const entry = trace ?? entryFor(label)
  return entry ? <Term entry={entry}>{label}</Term> : <>{label}</>
}
