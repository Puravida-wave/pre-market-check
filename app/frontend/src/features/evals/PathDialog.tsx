import { Budget, NearMisses, PathRow, SessionLine, SessionRule, StopHolds } from '@shared/components/PathReport'
import { Modal } from '../../components/Modal'
import type { Evals } from './queries'

/** The whole path check, as it wrote it: the rule of the session, each of its checks, what the guard stopped, and what the run used. Read only. */
export function PathDialog({ path, onClose }: { path: Evals['path']; onClose: () => void }) {
  return (
    <Modal open={path !== null} onClose={onClose} title="The path check" side>
      {path && (
        <div className="ev-path">
          <SessionRule path={path} />
          <SessionLine path={path} />
          <ul className="jp-rows sheet">
            {path.checks.map((check) => (
              <li key={check.id}>
                <PathRow c={check} listed />
              </li>
            ))}
          </ul>
          <StopHolds path={path} />
          <NearMisses calls={path.blocked_calls} />
          <Budget b={path.budget} />
        </div>
      )}
    </Modal>
  )
}
