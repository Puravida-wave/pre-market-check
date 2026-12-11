import { useAsync } from './useAsync'

const readName = (): Promise<string> => Promise.resolve('Ana Silva')

/** Copy this: read one answer when the page opens. The hook says loading, then the answer or why it failed, and can read again. */
export function UseAsyncSample() {
  const name = useAsync(readName, [])
  if (name.status === 'loading') return <p>Reading the name.</p>
  if (name.status === 'error') return <p role="alert">{name.error}</p>
  return <p>Signed in as {name.data}. <button type="button" onClick={name.reload}>Read again</button></p>
}
