import type { ReactNode } from 'react'
import { FleetArrow } from './FleetArrow'

/** One stage of the flow, one item of the diagram's list, and the arrow to the next one under it (the last has none). */
export function FleetStage({ name, last = false, children }: { name: string; last?: boolean; children: ReactNode }) {
  return (
    <li className="dx-fleet-stage" data-stage={name}>
      {children}
      {!last && <FleetArrow />}
    </li>
  )
}
