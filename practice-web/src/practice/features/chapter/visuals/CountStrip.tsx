import type { CountStrip as Strip } from '../../../happened/visuals/types'

/** Boxes joined by arrows: how many were read, and what is left after each question, then the verdict. */
export function CountStrip({ strip }: { strip: Strip }) {
  return (
    <section className="strip" aria-label={strip.title}>
      <h3>{strip.title}</h3>
      <ol className="strip-steps">
        {strip.steps.map((s, i) => (
          <li key={i} data-tone={s.tone}>
            {i > 0 && <span className="strip-arrow" aria-hidden="true">→</span>}
            <span className="strip-box"><b>{s.value}</b></span>
            <span className="strip-label">{s.label}</span>
          </li>
        ))}
        <li data-verdict={strip.verdict.ready ? 'ready' : 'not-ready'}>
          <span className="strip-arrow" aria-hidden="true">→</span>
          <span className="strip-verdict">{strip.verdict.label}</span>
        </li>
      </ol>
    </section>
  )
}
