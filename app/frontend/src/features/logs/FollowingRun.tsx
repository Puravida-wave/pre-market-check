import { FOLLOW_SECONDS } from '../../api/follow'

/** The one line that says the screen is following a run: the log is read again on its own, and until when. */
export function FollowingRun() {
  return <p className="dx-lg-following" role="status">Following the run: this log is read again every {FOLLOW_SECONDS} seconds until the run ends.</p>
}
