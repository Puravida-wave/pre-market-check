import type { AllowedLine } from './types'

interface AllowedLinesProps {
  allowed: AllowedLine[]
  /** A line was chosen: it goes to the input line, and is not run. */
  onPick: (line: string) => void
}

/**
 * The lines the guard lets through, each with the few words the server gives for it, so that a person can see what may be typed. Each line is a button
 * that puts it on the input line, where it can be changed before it is sent: a click runs nothing.
 */
export function AllowedLines({ allowed, onPick }: AllowedLinesProps) {
  return (
    <section className="dx-tm-block" aria-label="What a line may be">
      <p className="dx-tm-info">A line may be one of these. Choose one to put it on the input line below, change it if you need to, and send it with Enter:</p>
      <ul className="dx-tm-allowed" aria-label="Lines the guard allows">
        {allowed.map((one) => (
          <li key={one.line}>
            <button type="button" className="dx-tm-command" onClick={() => onPick(one.line)}>{one.line}</button> {one.what}
          </li>
        ))}
      </ul>
    </section>
  )
}
