import { useEffect, useLayoutEffect, useRef } from 'react'
import './processes.css'

/**
 * What a process printed in a scrolling box, monospace, the newest line at the foot. While the person has not scrolled up it keeps the newest line in view
 * as more arrives; a person who scrolled up to read is left where they are. Whether the foot is in view is the browser's to say (an observer on a mark at
 * the end), so the page works out no position of its own. With no observer to ask, the box follows.
 */
export function OutputBox({ output }: { output: string }) {
  const box = useRef<HTMLPreElement>(null)
  const foot = useRef<HTMLSpanElement>(null)
  const following = useRef(true)
  useEffect(() => {
    const mark = foot.current
    if (mark === null || typeof IntersectionObserver === 'undefined') return undefined
    const watch = new IntersectionObserver((entries) => {
      const [entry] = entries
      if (entry !== undefined) following.current = entry.isIntersecting
    }, { root: box.current })
    watch.observe(mark)
    return () => watch.disconnect()
  }, [])
  useLayoutEffect(() => {
    const element = box.current
    if (element !== null && following.current) element.scrollTop = element.scrollHeight
  }, [output])
  return (
    <pre ref={box} className="dx-proc-output" role="region" aria-label="What it printed" tabIndex={0}>
      {output}
      <span ref={foot} />
    </pre>
  )
}
