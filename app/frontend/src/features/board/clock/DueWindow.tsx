import type { ClockCapture } from '../types'

/**
 * The window a capture is due in, from the place of the time the server says it is due from to the place of the capture, each the server's minutes
 * from the first open: nothing when the server could not place either.
 */
export function DueWindow({ capture }: { capture: ClockCapture }) {
  if (capture.due_minute === null || capture.at_minute === null) return null
  return <line className="dx-chart-due" x1={capture.due_minute} x2={capture.at_minute} y1={5} y2={5} vectorEffect="non-scaling-stroke" />
}
