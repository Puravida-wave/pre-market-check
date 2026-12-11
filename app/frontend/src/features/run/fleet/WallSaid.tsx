import type { Controls } from '../../../api/controls'
import { NotRecorded } from '../../../components/NotRecorded'

/** How a wall of the harness stands now, as GET /controls says it: whether it holds, then its sentence. A wall the server does not list is not recorded. */
export function WallSaid({ wall }: { wall: NonNullable<Controls['harness']>[number] | undefined }) {
  if (wall === undefined) return <NotRecorded />
  return <>{wall.ok ? 'Holds' : 'Does not hold'}. {wall.sentence}</>
}
