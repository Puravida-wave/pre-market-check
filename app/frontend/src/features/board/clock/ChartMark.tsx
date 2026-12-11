/**
 * A mark at one place on the line of the day, the full height of the lane: a whole hour of the grid, a capture, the as-of time or now, at the
 * server's minutes from the first open (`x`). A place the server could not give (null) is not drawn.
 */
export function ChartMark({ x, kind }: { x: number | null; kind: 'hour' | 'capture' | 'as-of' | 'now' }) {
  return x === null ? null : <line className={`dx-chart-${kind}`} x1={x} x2={x} y1={0} y2={10} vectorEffect="non-scaling-stroke" />
}
