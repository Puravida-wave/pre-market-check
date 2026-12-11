/** The server's sentence about the record, as it came: an alert when it found the record broken. Nothing when it gave none (`problems` says why). */
export function HistorySaid({ intact, sentence }: { intact: boolean | null; sentence: string | null }) {
  if (sentence === null) return null
  return <p className="dx-hs-said" role={intact === false ? 'alert' : undefined} data-broken={intact === false || undefined}>{sentence}</p>
}
