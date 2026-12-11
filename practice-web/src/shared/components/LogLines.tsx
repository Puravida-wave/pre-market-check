/** One line of a log as a person reads it: when, who, what in one sentence, and a word when it was stopped or failed. */
export interface LogLine {
  /** What tells this line from the others. */
  key: string
  time: string
  who: string
  text: string
  /** "stopped", "failed": what marks the line. Null for a line that went through. */
  flag: string | null
}

/** The lines of a log, newest where the app puts them, each with its time and who; a stopped or failed line says so in a word. */
export function LogLines({ label, lines }: { label: string; lines: LogLine[] }) {
  return (
    <ol className="evidence-log" aria-label={label}>
      {lines.map((line) => (
        <li key={line.key} data-blocked={line.flag !== null || undefined}>
          <span className="evidence-time">{line.time}</span> <b>{line.who} </b>{line.text}
          {line.flag !== null && <span className="chip log-blocked">{line.flag}</span>}
        </li>
      ))}
    </ol>
  )
}
