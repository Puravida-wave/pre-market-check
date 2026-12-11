import type { ReactNode } from 'react'

/**
 * The title of a screen, and the one sentence that answers what the screen is for. Nothing else comes before it. `aside` stands after the sentence: the
 * pill of the next opens, or the one button of the screen's head. The title gives way before the aside drops below it (see layout.css).
 */
export function ScreenHead({ title, answer, aside }: { title: string; answer: string; aside?: ReactNode }) {
  return (
    <header className="dx-head">
      <div className="dx-head-title">
        <h1>{title}</h1>
        <p data-first-answer>{answer}</p>
      </div>
      {aside}
    </header>
  )
}
