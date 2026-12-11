import { numberOfRow } from '../../lib/counting'
import { keyedTexts } from '../../lib/rowKeys'
import { EmptyWord } from './EmptyWord'

/** A text file, line by line with line numbers, the cited line marked. An empty line is the word "empty". */
export function TextView({ lines, line }: { lines: readonly string[]; line: number | null }) {
  return (
    <div className="grid-box" tabIndex={0} role="region" aria-label="Lines of the file">
      <ol className="textlines">
        {keyedTexts(lines).map((row, at) => {
          const number = numberOfRow(at)
          return (
            <li key={row.key} data-hit={number === line || undefined} aria-current={number === line ? 'true' : undefined}>
              <span className="ln num">{number}</span>
              <span className="line-text">{row.text === '' ? <EmptyWord what="line" /> : row.text}</span>
            </li>
          )
        })}
      </ol>
    </div>
  )
}
