import { NotRecorded } from './NotRecorded'

/** The words the server gave, or, when it gave none (null, or empty), that it did not record them. */
export function Said({ words }: { words: string | null }) {
  return words === null || words === '' ? <NotRecorded /> : <>{words}</>
}
