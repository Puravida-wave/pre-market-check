import type { LondonVisual as Data } from '../../../happened/visuals/types'
import type { FileTarget } from '../../files/FilesTab'
import { Tag } from '../Tag'
import { CiteChip } from '../CiteChip'
import { Frame, Panel } from './Frame'

/** The London finding statement by statement with the files and lines the agent quoted, and who does what from the draft to the desk. */
export function LondonVisual({ data, onOpenFile }: { data: Data; onOpenFile: (target: FileTarget) => void }) {
  return (
    <Frame summary={data.summary} className="visual-london">
      <Panel title={`The ${data.title} finding, as drafted`}>
        <div className="vtable-wrap">
          <table className="vtable">
            <thead><tr><th scope="col">Kind</th><th scope="col">Statement</th><th scope="col">Source</th></tr></thead>
            <tbody>
              {data.statements.map((s, i) => (
                <tr key={i} data-guess={s.kind === 'Guess' || undefined}>
                  <th scope="row">{s.kind}</th>
                  <td>{s.text}</td>
                  <td>{s.sources.length ? <span className="sources">{s.sources.map((c) => <CiteChip key={c.text} cite={c} onOpenFile={onOpenFile} />)}</span> : <span className="none">None</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
      <Panel title="Who does what, from draft to desk">
        <ol className="who-flow">
          {data.flow.map((f, i) => (
            <li key={i}>
              {i > 0 && <span className="flow-arrow" aria-hidden="true">→</span>}
              <div className="flow-step">
                <small>{f.actor}</small>
                <b>{f.label}</b>
                {f.chip && <Tag chip={f.chip} />}
                <span>{f.detail}</span>
              </div>
            </li>
          ))}
        </ol>
      </Panel>
    </Frame>
  )
}
