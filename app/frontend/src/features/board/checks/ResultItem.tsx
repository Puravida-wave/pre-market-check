import { StatePill } from '@shared/components/Pills'
import type { Morning } from '../../../api/morning'
import { EmptyOr } from '../../../components/EmptyOr'
import { NoteBox } from '../../../components/NoteBox'
import { hrefOf } from '../../../lib/hash'
import { SourceButton } from '../../file/SourceButton'
import type { MatrixItem } from '../types'
import { checkSentence, findItem } from './items'
import { ResultNote } from './ResultNote'

/**
 * One item of a result: its state, what was observed against what was expected, the rows it rests on (each opens the file at that line, after the
 * result closes: `beforeFile`), its owner, the agents' note, and the draft written to its owner, which is decided under To decide. What carries the item
 * is what the checks table gave for it: the draft that carries it and its blocker, as the server named them, and nothing is looked up here. A person
 * may add a note on it, under their own name.
 */
export function ResultItem({ carried, morning, beforeFile }: { carried: MatrixItem; morning: Morning; beforeFile: () => void }) {
  const { item_id: itemId, blocker, draft } = carried
  const item = findItem(morning.morning.items, itemId)
  if (item === undefined) return <p className="dx-none">The run lists no item {itemId}.</p>
  return (
    <article className="dx-result-item" aria-label={itemId}>
      <p><StatePill state={item.state} /> <span className="mono">{item.item_id}</span> · {checkSentence(item)}</p>
      <p>Observed: <EmptyOr text={item.observed} />. Expected: <EmptyOr text={item.expected} />.</p>
      <p className="dx-meta">
        Rows: {item.sources.length === 0
          ? 'none cited'
          : item.sources.map(({ file, line }) => <SourceButton key={`${file}:${line}`} day={morning.day} file={file} line={line} before={beforeFile} />)}
      </p>
      <p className="dx-meta">Owner <b><EmptyOr text={item.owner} word="not set" /></b>{blocker?.next_step ? ` · Next: ${blocker.next_step}` : ''}</p>
      {blocker && <ResultNote blocker={blocker} />}
      {draft && <p>The draft {draft} carries it. <a href={hrefOf('to-decide')}>Read and decide it under To decide</a></p>}
      <NoteBox about={{ kind: 'item', id: item.item_id }} />
    </article>
  )
}
