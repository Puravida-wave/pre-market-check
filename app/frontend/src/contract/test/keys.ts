// The key table of the contract, keys.json: the one the backend's tests hold docs/dashboard/contract.md and the server's models to. The page's own types
// come from the server's OpenAPI document, and the server checks every answer it gives against its model, so the page keeps no reader of keys. The table
// is read here for one question: which row of the contract does a recorded request belong to?
import TABLE from '@contract/keys.json'

const ROWS: Record<string, unknown> = TABLE
const ANOTHER_ROW = /^=(.+)$/
const A_FILE_OF_A_DAY = /^\/api\/days\/[^/]+\/file$/
const A_PROCESS = /^\/api\/processes\/[^/]+$/

/** The row an answer belongs to: `GET /api/days/{day}/file` for `GET /api/days/practice/file?path=x`, `GET /api/processes/{id}` for `GET /api/processes/p1`. */
export function endpointOf(method: string, path: string): string {
  const [address = ''] = path.split('?')
  if (A_FILE_OF_A_DAY.test(address)) return `${method} /api/days/{day}/file`
  return `${method} ${A_PROCESS.test(address) ? '/api/processes/{id}' : address}`
}

/** The shape the table gives an endpoint. A row that points at another row (`=GET /api/board`) is followed. An endpoint the table does not have is an error. */
export function shapeOf(endpoint: string): unknown {
  const shape = ROWS[endpoint]
  if (shape === undefined) throw new Error(`keys.json has no row for ${endpoint}.`)
  const other = typeof shape === 'string' ? ANOTHER_ROW.exec(shape)?.[1] : undefined
  return other === undefined ? shape : shapeOf(other)
}
