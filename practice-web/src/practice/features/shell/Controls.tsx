import type { ConnectionKind } from '../../../shared/api/live'
import { useLive } from '../../state/live'

function describeConnection(kind: ConnectionKind): { label: string; title: string } {
  switch (kind) {
    case 'live':
      return { label: 'Live', title: 'Connected to the server.' }
    case 'connecting':
      return { label: 'Connecting', title: 'Opening the live connection to the server.' }
    case 'polling':
      return { label: 'Refreshing every 2 seconds', title: "The live link to the app's server is down, so this screen asks the server for news every 2 seconds. Nothing is lost." }
    case 'offline':
      return { label: 'Server not reachable', title: 'The app cannot reach the server. It keeps trying.' }
  }
}

export function Connection() {
  const kind = useLive((s) => s.connection)
  const { label, title } = describeConnection(kind)
  return (
    <span className="conn" data-kind={kind} role="status" title={title}>
      <i aria-hidden="true" />
      {label}
    </span>
  )
}
