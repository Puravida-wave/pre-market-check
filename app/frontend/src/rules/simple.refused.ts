import { isRecord } from '@shared/api/json'
import { readBy } from '../contract/test/facts'
import { recorded, type Recorded } from '../contract/test/recorded'

/** The `message` of a refusal as it was recorded: `{"error": {"code", "message"}}`. A refusal without one is an error, never a message of nothing. */
export function messageOf(one: Recorded): string {
  const error = isRecord(one.answer) ? one.answer.error : undefined
  if (!isRecord(error) || typeof error.message !== 'string') {
    throw new Error(`The recorded answer ${one.name} was refused (${one.status}) and holds no {"error": {"message"}}: the contract says every refusal does.`)
  }
  return error.message
}

/**
 * What the server said, word for word, when it refused the answer a screen opens on at one moment of the recorded morning, or null when it did not.
 * The answer is the one the contract says the screen opens on (`readBy`: Today opens on the board), and what the server did with it is the recording's:
 * the page sets no mark for this, and nothing the page shows is read here. The shell reads other answers for every screen, and a refusal of one of those
 * is not the screen's own.
 */
export function refusalOpenedOn(moment: string, screen: string): string | null {
  const one = recorded(`${moment}.${readBy(screen)}`)
  return one.status >= 400 ? messageOf(one) : null
}
