import { useEffect, useState } from 'react'
import { PlaceholderScreen } from '../components/PlaceholderScreen'

/**
 * What the page shows while the first screen's code is fetched: the name of the product, and a line that says what is being read. The status region is
 * drawn first and empty, and the words come into it a moment later: a region that appears with its words in it is not announced by most screen readers.
 */
export function StartingUp() {
  const [told, setTold] = useState(false)
  useEffect(() => setTold(true), [])
  return (
    <main id="dx-main" className="dx-main">
      <h1 className="dx-wait-title">Pre-market checks</h1>
      <div className="dx-loading">
        <p className="dx-reading" role="status">{told ? 'Reading the desk.' : ''}</p>
        <PlaceholderScreen />
      </div>
    </main>
  )
}
