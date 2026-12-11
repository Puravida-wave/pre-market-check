import { hhmm } from '../../../../shared/lib/clock'
import type { AlertsVisual as Data } from '../../../happened/visuals/types'
import { CountStrip } from './CountStrip'
import { Frame, Panel } from './Frame'

const stamp = (iso: string): string => `${iso.slice(0, 10)} ${hhmm(iso)}`

/** The alerts file as it arrived, with the rows that block marked, and what the simple check and the system each make of it. */
export function AlertsVisual({ data }: { data: Data }) {
  return (
    <Frame summary={data.summary} className="visual-alerts">
      <Panel title={`${data.file}, as it arrived`} aside={<code className="cite">{data.file} · lines {data.rows[0]?.line} to {data.rows[data.rows.length - 1]?.line}</code>}>
        <div className="vtable-wrap">
          <table className="vtable">
            <thead><tr><th scope="col">category</th><th scope="col">level</th><th scope="col">acknowledged</th><th scope="col">alertObjectName</th><th scope="col">timestamp</th></tr></thead>
            <tbody>
              {data.rows.map((r) => (
                <tr key={r.line} data-blocks={r.blocks || undefined}>
                  <td>{r.category}</td>
                  <td>{r.level}{r.blocks && <span className="blocks-tag">blocks</span>}</td>
                  <td>{r.acknowledged ? 'True' : 'False'}</td>
                  <td>{r.name}</td>
                  <td>{stamp(r.at)}Z</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
      <div className="strips">
        <CountStrip strip={data.simple} />
        <CountStrip strip={data.system} />
      </div>
    </Frame>
  )
}
