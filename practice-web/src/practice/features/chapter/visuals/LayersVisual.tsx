import { Icon } from '../../../../shared/ui/Icon'
import type { LayerId, LayersVisual as Data } from '../../../happened/visuals/types'
import { LAYER_IDS } from '../../../happened/visuals/types'
import { Frame, Panel } from './Frame'

const LAYERS: Record<LayerId, { name: string; note: string }> = {
  prompt: { name: 'Instructions in the prompt', note: 'Asks it not to. It can be talked round.' },
  rules: { name: 'Permission rules', note: 'Deny editing settings and data files.' },
  hook: { name: 'The hook', note: 'Checks every action before it runs. Exit code 2 blocks it.' },
}

/** Where along the layers a request ended: it passed every layer before the one that stopped it, and nothing after. */
function Cell({ layer, stoppedBy }: { layer: LayerId; stoppedBy: LayerId }) {
  const at = LAYER_IDS.indexOf(layer)
  const stop = LAYER_IDS.indexOf(stoppedBy)
  if (at === stop) return <td data-state="stopped" data-layer-name={LAYERS[layer].name}><span className="layer-stop"><Icon name="x" size={14} strokeWidth={2.6} /><span className="sr-only">stopped here</span></span></td>
  const name = LAYERS[layer].name
  return at < stop ? <td data-state="passed" data-layer-name={name}><span className="layer-pass"><span className="sr-only">passed</span></span></td> : <td data-state="after" data-layer-name={name} />
}

/** The requests down the side and the three layers across: which layer stopped which request, with the log as the hook wrote it. */
export function LayersVisual({ data }: { data: Data }) {
  return (
    <Frame summary={data.summary} className="visual-layers">
      <Panel title="Which layer stops which request">
        <div className="layers">
          <div className="layers-main">
          <div className="vtable-wrap">
            <table className="vtable vtable-layers">
              <caption className="sr-only">Which layer stopped which request</caption>
              <thead>
                <tr>
                  <th scope="col">Request</th>
                  {LAYER_IDS.map((id, i) => <th key={id} scope="col" data-layer={id}><small>Layer {i + 1}</small>{LAYERS[id].name}<span>{LAYERS[id].note}</span></th>)}
                </tr>
              </thead>
              <tbody>
                {data.requests.map((r) => (
                  <tr key={r.key}>
                    <th scope="row">{r.action}{r.times > 1 ? ` (×${r.times})` : ''}<small>{r.reason}</small></th>
                    {LAYER_IDS.map((id) => <Cell key={id} layer={id} stoppedBy={r.stoppedBy} />)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {data.also.length > 0 && (
            <div className="layers-also" role="group" aria-label="Also blocked">
              <h4>Also blocked</h4>
              <ul>
                {data.also.map((r) => <li key={r.key}>{r.action}{r.times > 1 ? ` (×${r.times})` : ''}<small>{r.reason} Stopped by {LAYERS[r.stoppedBy].name.toLowerCase()}.</small></li>)}
              </ul>
            </div>
          )}
          </div>
          <div className="layers-log" role="group" aria-label="The log">
            <h4>The log</h4>
            {data.log.map((block, i) => <pre key={i}>{block.join('\n')}</pre>)}
          </div>
        </div>
      </Panel>
    </Frame>
  )
}
