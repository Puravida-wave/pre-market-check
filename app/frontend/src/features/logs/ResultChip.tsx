import { NotRecorded } from '../../components/NotRecorded'
import { toneOf } from './resultTone'

/** The result of a row, in the server's word and a tone for the eye. A row with no result says so. */
export function ResultChip({ result }: { result: string | null }) {
  if (result === null) return <NotRecorded />
  return <span className="dx-lg-result" data-tone={toneOf(result)}>{result}</span>
}
