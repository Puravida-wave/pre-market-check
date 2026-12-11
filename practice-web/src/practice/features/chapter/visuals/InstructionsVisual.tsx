import { Icon } from '../../../../shared/ui/Icon'
import type { Chip } from '../../../happened/types'
import type { InstructionCell, InstructionsVisual as Data } from '../../../happened/visuals/types'
import type { FileTarget } from '../../files/FilesTab'
import { CiteChip } from '../CiteChip'
import { Tag } from '../Tag'
import { Frame, Panel } from './Frame'

function Cell({ cell, chip }: { cell: InstructionCell; chip?: Chip }) {
  return (
    <div className="chain-cell" data-stops={cell.stops || undefined} data-missing={cell.missing || undefined}>
      {chip ? <Tag chip={chip} /> : <b>{cell.title}</b>}
      {chip && cell.title !== chip.label && <b>{cell.title}</b>}
      {cell.sub && <span>{cell.sub}</span>}
    </div>
  )
}

const Arrow = ({ stops }: { stops?: boolean }) => <span className="chain-arrow" data-stops={stops || undefined} aria-hidden="true">{stops ? <Icon name="x" size={14} strokeWidth={2.6} /> : '→'}</span>

/** Last night's instructions followed from the request through the change record into this morning's live settings, and where each one stops. */
export function InstructionsVisual({ data, onOpenFile }: { data: Data; onOpenFile: (target: FileTarget) => void }) {
  return (
    <Frame summary={data.summary} className="visual-instructions">
      <Panel title="Last night's instructions, against what went live" aside={<code className="cite">risk_instructions.csv</code>}>
        <div className="chain" role="table" aria-label="Instruction, change record, live this morning, outcome">
          <div className="chain-head" role="row">
            {['Instruction', 'Change record', 'Live this morning', 'Outcome'].map((h) => <span key={h} role="columnheader">{h}</span>)}
          </div>
          {data.rows.map((r) => (
            <div key={r.key} className="chain-row" role="row">
              <span role="cell"><Cell cell={r.instruction} /></span>
              <Arrow />
              <span role="cell"><Cell cell={r.change} /></span>
              <Arrow stops={r.change.stops} />
              <span role="cell"><Cell cell={r.live} /></span>
              <Arrow />
              <span role="cell"><Cell cell={r.outcome} chip={r.outcome.chip} /></span>
            </div>
          ))}
        </div>
      </Panel>
      {data.joined && (
        <Panel title={data.joined.title} className="joined">
          <dl className="joined-lines">
            {data.joined.lines.map((l) => (
              <div key={l.label}>
                <dt>{l.label}</dt>
                <dd>{l.text}{l.cite && <> <CiteChip cite={l.cite} onOpenFile={onOpenFile} /></>}</dd>
              </div>
            ))}
            <div className="joined-finding">
              <dt>{data.joined.findings.length === 0 ? 'Without it' : data.joined.together ? 'Joined' : 'In the findings'}</dt>
              <dd>
                {data.joined.findings.length === 0 ? 'Separate checks each see one piece. The findings appear when the run ends.' : (
                  <>
                    {!data.joined.together && <p>{data.joined.name} shows up in {data.joined.findings.length === 1 ? 'this finding' : data.joined.findings.length === 2 ? 'both findings' : `all ${data.joined.findings.length} findings`}, each with its sources.</p>}
                    {data.joined.findings.map((f) => (
                      <span key={f.title} className="joined-one">{f.title}<span className="joined-sources">{f.sources.map((c) => <CiteChip key={c.text} cite={c} onOpenFile={onOpenFile} />)}</span></span>
                    ))}
                  </>
                )}
              </dd>
            </div>
          </dl>
        </Panel>
      )}
    </Frame>
  )
}
