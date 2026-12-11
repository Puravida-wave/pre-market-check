import type { StartPlace } from '../api/start'
import { StartLink } from './StartLink'

const PLACES: StartPlace[] = [
  { id: 'practice', title: 'Practice', sentence: 'Learn the eight chapters on the practice morning.', url: 'http://127.0.0.1:8765/', mode: null },
  { id: 'app', title: 'App', sentence: 'The desk works here.', url: 'http://127.0.0.1:8800/#/markets', mode: 'sandbox' },
]

/** Copy this: the link back to the start page, in the bar. Give it the places the server listed; with one place, or before they are known, it draws nothing. */
export function StartLinkSample() {
  return <StartLink places={PLACES} />
}
