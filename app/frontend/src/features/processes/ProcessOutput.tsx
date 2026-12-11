import { OutputBox } from './OutputBox'

/** Everything a process printed, as it printed it. It says that nothing was printed, and that only the end was kept when the server says so. */
export function ProcessOutput({ output, truncated }: { output: string; truncated: boolean }) {
  if (output === '') return <p className="dx-none">It has printed nothing.</p>
  return (
    <>
      {truncated && <p className="dx-note">This is the end of what it printed: the server kept only that.</p>}
      <OutputBox output={output} />
    </>
  )
}
