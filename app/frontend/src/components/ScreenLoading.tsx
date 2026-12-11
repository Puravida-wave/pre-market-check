import { useEffect, useState } from 'react'
import { PlaceholderScreen } from './PlaceholderScreen'

/**
 * What a screen shows while it is read for the first time, and what the page shows while the screen's own code is fetched: in words what is read, and
 * the shape of the screen, a sentence and its first cards, as grey blocks. The status region is drawn first and empty, and the words come into it a
 * moment later: a region that appears with its words in it is not announced by most screen readers.
 */
export function ScreenLoading({ what }: { what: string }) {
  const [told, setTold] = useState(false)
  useEffect(() => setTold(true), [])
  return (
    <div className="dx-loading">
      <p className="dx-reading" role="status">{told ? `Reading ${what}.` : ''}</p>
      <PlaceholderScreen />
    </div>
  )
}
