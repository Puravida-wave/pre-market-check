import { num } from '../../../../shared/lib/format'
import type { DayVisual as Data } from '../../../happened/visuals/types'
import { DayLine } from './DayLine'
import { Frame, Panel } from './Frame'

/** A figure with its thousands marked, or the text as it is when it is not a number. */
const money = (value: string): string => (value.trim() !== '' && !Number.isNaN(Number(value)) ? num(Number(value)) : value)

/** Each market on a line of 24 hours with NOW at the clock of the run, and the borrow rows as they arrived beside what a spreadsheet would show. */
export function DayVisual({ data }: { data: Data }) {
  return (
    <Frame summary={data.summary} className="visual-day">
      <Panel title="Each market on its own clock">
        <DayLine data={data.line} />
      </Panel>
      <Panel title="The borrow file, as it arrived" aside={<code className="cite">borrow_check.csv · lines {data.borrow[0]?.line} to {data.borrow[data.borrow.length - 1]?.line}</code>}>
        <div className="vtable-wrap">
          <table className="vtable vtable-borrow">
            <thead><tr><th scope="col">Bank</th><th scope="col" className="num">Requested</th><th scope="col" className="num">Approved, as it arrived</th><th scope="col" className="num">A spreadsheet shows</th></tr></thead>
            <tbody>
              {data.borrow.map((b) => (
                <tr key={b.line} data-blank={b.approved === null || undefined}>
                  <th scope="row">{b.bank}</th>
                  <td className="num">{money(b.asked)}</td>
                  <td className="num">{b.approved === null ? <span className="empty-cell" role="img" aria-label="empty cell">empty</span> : money(b.approved)}</td>
                  <td className="num">{b.approved === null ? <b className="sheet-zero">0</b> : money(b.approved)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </Frame>
  )
}
