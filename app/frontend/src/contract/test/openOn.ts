// Opens the whole App on the answers the real server gave at one moment of the recorded morning.
import { answerOf } from './recorded'
import { changesSeen, replayOf, type Sent } from './replay'
import { openApp, SCREENS } from './theirs'
import { textsAt } from './pick'

interface On {
  /** The screen, as it stands after the `#`: `/run`. Without it, Today. */
  hash?: string
  /** The names of the recorded answers to the changes the test will make (`decided.draft-approved`). */
  changes?: readonly string[]
}

/** The page that is open, as the fake server saw it. */
export interface Opened {
  /** Every request the page made so far, in order, as `GET /api/meta`: the method and the address with its query. */
  asked(): string[]
  /** Every change the page sent so far, in order. */
  sent(): Sent[]
  /** Every request so far that no recorded answer was found for. The page was told it could not reach the server. A test should find this list empty. */
  unanswered(): string[]
  /** From now on a read is answered as at another moment: what the page reads after a change. */
  moveTo(moment: string): void
}

/** The day the desk opened on at a moment, as the server's own GET /meta says it: the page asks for this day, as it would with `?day=` in its address. */
function dayOf(moment: string): string {
  const [day] = textsAt(answerOf(`${moment}.meta`), 'day')
  if (day === undefined) throw new Error(`The recorded GET /api/meta at ${moment} names no day.`)
  return day
}

/**
 * Draw the whole page as a browser would at this moment: the App's own client asks a fake server, which answers with what the real server answered then.
 * The screens' chunks are fetched first, as in a browser that has them already, so a test waits for the server's answer and never for a file.
 */
export async function openOn(moment: string, { hash, changes }: On = {}): Promise<Opened> {
  const replay = replayOf(moment, changes)
  await Promise.all(SCREENS.map((screen) => screen.load()))
  const { server } = openApp({ hash, search: `?day=${dayOf(moment)}`, answers: replay.answers })
  return {
    asked: server.asked,
    sent: () => changesSeen(server.seen),
    unanswered: () => replay.unanswered(server.asked()),
    moveTo: replay.moveTo,
  }
}
