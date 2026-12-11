import { NotRecorded } from '../../components/NotRecorded'
import { JsonTree } from './JsonTree'

/** What the row read, exactly as it arrived, in a dark block. A row that recorded none says so. */
export function PanelRead({ read }: { read: unknown }) {
  return (
    <>
      <p className="dx-lg-eyebrow">What it read</p>
      <div className="dx-lg-read">{read === null ? <NotRecorded /> : <JsonTree value={read} />}</div>
    </>
  )
}
