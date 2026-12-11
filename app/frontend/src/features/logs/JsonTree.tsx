import { isRecord } from '@shared/api/json'

function entriesOf(value: unknown): [string, unknown][] | null {
  if (Array.isArray(value)) return value.map((entry: unknown, at): [string, unknown] => [String(at), entry])
  return isRecord(value) ? Object.entries(value) : null
}

/**
 * A parsed JSON value as nested lists: each key and its value, nothing hidden and nothing worked out. Strings are in quotes so that "" and null are
 * not the same.
 */
export function JsonTree({ value }: { value: unknown }) {
  if (value === null) return <span className="dx-json-null">null</span>
  const entries = entriesOf(value)
  if (entries === null) return <span className="dx-json-val">{typeof value === 'string' ? `"${value}"` : String(value)}</span>
  if (entries.length === 0) return <span className="dx-json-null">{Array.isArray(value) ? 'empty list' : 'empty object'}</span>
  return (
    <ul className="dx-json">
      {entries.map(([key, entry]) => <li key={key}><span className="dx-json-key">{key}:</span> <JsonTree value={entry} /></li>)}
    </ul>
  )
}
