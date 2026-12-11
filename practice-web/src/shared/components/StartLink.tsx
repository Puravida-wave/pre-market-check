import { hasChoice, startAddress, type StartPlace } from '../api/start'

/**
 * The one link in the bar of both apps that goes back to the start page. It is drawn only when there is something to choose, that is when two places are running,
 * and not while the places are not known yet.
 */
export function StartLink({ places }: { places: StartPlace[] | null }) {
  const href = hasChoice(places) ? startAddress(places, document.baseURI) : null
  return href === null ? null : <a className="btn btn-ghost btn-sm" href={href}>Start</a>
}
