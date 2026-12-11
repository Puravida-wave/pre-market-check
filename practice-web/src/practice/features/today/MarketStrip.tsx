import type { RunState } from '../../../shared/api/types'
import { marketCells } from '../../happened/visuals/day'
import { Tag } from '../chapter/Tag'

/** Every market and where it is in its day, from the last run: the first thing a desk looks at in the morning. */
export function MarketStrip({ run }: { run: RunState | null }) {
  const cells = marketCells(run)
  return (
    <section className="happened market-strip" aria-label="The markets">
      <h2 className="eyebrow">The markets</h2>
      {cells.length === 0 ? <p className="happened-todo">No run yet, so the markets are not read.</p> : (
        <ul>
          {cells.map((c) => (
            <li key={c.key}>
              <b>{c.name}</b>
              <Tag chip={c.chip} />
              <span>{c.detail}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
