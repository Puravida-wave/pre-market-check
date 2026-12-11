import { Icon } from '../../../shared/ui/Icon'
import { Glossed } from '../../../shared/components/Term'
import { isTodo, type Happened, type ItemCard } from '../../happened'
import type { Visual as VisualData } from '../../happened/visuals'
import type { FileTarget } from '../files/FilesTab'
import { CiteChip } from './CiteChip'
import { Tag } from './Tag'
import { Visual } from './visuals/Visual'

function Card({ card, onOpenFile }: { card: ItemCard; onOpenFile: (target: FileTarget) => void }) {
  return (
    <li className="item-card">
      <p className="item-card-head"><Tag chip={card.chip} trace={card.trace} /><b>{card.title}</b></p>
      {card.text && <p className="item-card-text"><Glossed text={card.text} /></p>}
      {card.lines && <ul className="item-card-lines">{card.lines.map((line, i) => <li key={i}>{line}</li>)}</ul>}
      {card.cite && <CiteChip cite={card.cite} onOpenFile={onOpenFile} />}
      {card.link && <a className="card-link" href={card.link.href}>{card.link.text}</a>}
    </li>
  )
}

/** What the system produced for this task: a status chip and a headline, up to three cards, a labelled line or two, and what is now in place. */
export function WhatHappened({ happened, visual, concise, onOpenFile }: { happened: Happened; visual: VisualData | null; concise?: boolean; onOpenFile: (target: FileTarget) => void }) {
  return (
    <section className="result" aria-label={concise ? 'Result' : 'What happened'}>
      <h3 className="eyebrow">{concise ? 'Result' : 'What happened'}</h3>
      {isTodo(happened) ? (
        <>
          <p className="happened-todo">{happened.todo}</p>
          {visual && <Visual data={visual} onOpenFile={onOpenFile} />}
        </>
      ) : (
        <>
          <p className="happened-head" aria-live="polite"><Tag chip={happened.chip} /><span className="happened-headline">{happened.headline}</span></p>
          {happened.detail && <p className="happened-detail"><Glossed text={happened.detail} /></p>}
          {visual && <Visual data={visual} onOpenFile={onOpenFile} />}
          {concise && !(happened.cards.length || happened.notes.length || happened.inPlace) ? null : concise ? (
            <details className="evidence-more">
              <summary>The detail, each item with its file and line</summary>
              <div className="result">
                {happened.cards.length > 0 && <ul className="item-cards" data-count={happened.cards.length}>{happened.cards.map((c) => <Card key={c.key} card={c} onOpenFile={onOpenFile} />)}</ul>}
                {happened.notes.map((n) => <p key={n.label + n.text} className="happened-note"><span className="note-label">{n.label}</span><Glossed text={n.text} /></p>)}
                {happened.inPlace && <p className="in-place"><Icon name="check-circle" size={20} /><span><b>Now in place:</b> {happened.inPlace}</span></p>}
              </div>
            </details>
          ) : (
            <>
              {happened.cards.length > 0 && <ul className="item-cards" data-count={happened.cards.length}>{happened.cards.map((c) => <Card key={c.key} card={c} onOpenFile={onOpenFile} />)}</ul>}
              {happened.notes.map((n) => <p key={n.label + n.text} className="happened-note"><span className="note-label">{n.label}</span><Glossed text={n.text} /></p>)}
              {happened.inPlace && <p className="in-place"><Icon name="check-circle" size={20} /><span><b>Now in place:</b> {happened.inPlace}</span></p>}
            </>
          )}
        </>
      )}
    </section>
  )
}
