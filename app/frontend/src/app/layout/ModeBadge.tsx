/** The sentence of each mode, as the contract words it. It is read out with the badge; the bar's tint and the title of the tab differ too. */
const SENTENCE: Record<'sandbox' | 'real', string> = {
  sandbox: "A copy of the morning. Nothing here reaches the desk's record.",
  real: "What you decide here goes on the desk's record.",
}

/** The mode as a badge beside the name, in a word: Sandbox cannot be mistaken for the real record. Old data says so beside it. */
export function ModeBadge({ mode, old }: { mode: string | undefined; old: boolean }) {
  const kind = mode === 'sandbox' ? 'sandbox' : 'real'
  return (
    <>
      {mode !== undefined && (
        <p className="dx-mode" data-mode={kind}>{kind === 'sandbox' ? 'Sandbox' : 'Real'}<span className="sr-only">. {SENTENCE[kind]}</span></p>
      )}
      {old && <p className="dx-old-chip">Old data</p>}
    </>
  )
}
