import { StatePill } from '../../../shared/components/Pills'
import { Term } from '../../../shared/components/Term'
import { ruleEntry } from '../../../shared/lib/trace'
import type { FileTarget } from '../files/FilesTab'
import { itemSentence, rawLines, sourcesOf, subjectOf, type ListedItem } from './items'
import { Sources } from './SourceChips'

/**
 * The items the checks flagged, one to a block: the thing, the check it came from, the state as the engine says it, one sentence,
 * where it came from, and the code's own words one click away.
 */
export function ItemList({ items, onOpenFile }: { items: ListedItem[]; onOpenFile: (target: FileTarget) => void }) {
  return (
    <ul className="items" aria-label="What the checks flagged">
      {items.map(({ check, item }) => {
        const who = subjectOf(item)
        const says = itemSentence(check, item)
        return (
          <li key={item.item_id} className="item" data-s={item.state}>
            <p className="item-head">
              <b className="item-name">{who.name}</b>
              <span className="item-check">{check.name}{who.region ? `, ${who.region}` : ''}</span>
              {item.rule ? <Term entry={ruleEntry(item.rule)}><StatePill state={item.state} /></Term> : <StatePill state={item.state} />}
              {item.incident && <span className="chip" title="Sent to its owner at once, whether or not its market is due.">Open incident</span>}
            </p>
            {says && <p className="item-says">{says}</p>}
            {item.notes && <p className="item-note small muted">{item.notes}</p>}
            <Sources list={sourcesOf(item)} onOpen={onOpenFile} />
            <details className="item-raw">
              <summary>Show the code's own words</summary>
              <pre className="item-raw-body">{rawLines(item).join('\n')}</pre>
            </details>
          </li>
        )
      })}
    </ul>
  )
}
