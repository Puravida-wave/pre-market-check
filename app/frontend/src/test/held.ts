/** An answer of the fake server that waits: give `until` as a reply's `held`, look at the page, and call `release` when the page should hear. */
export function held(): { until: Promise<void>; release: () => void } {
  let release: () => void = () => undefined
  const until = new Promise<void>((resolve) => {
    release = resolve
  })
  return { until, release }
}
