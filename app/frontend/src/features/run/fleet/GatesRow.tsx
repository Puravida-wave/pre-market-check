import type { TeamAgent } from '../../../api/agents'
import type { Gate } from './fleet'
import { GateNode } from './GateNode'

interface GatesRowProps {
  gates: readonly Gate[]
  guarded: readonly TeamAgent[]
  onOpen: (gate: Gate) => void
}

/** The hooks that stand at one place of the flow, each a gate. Nothing when there are none: no gate is made up. */
export function GatesRow({ gates, guarded, onOpen }: GatesRowProps) {
  if (gates.length === 0) return null
  return (
    <div className="dx-fleet-gates">
      {gates.map((gate) => <GateNode key={gate.key} gate={gate} guarded={guarded} onOpen={onOpen} />)}
    </div>
  )
}
