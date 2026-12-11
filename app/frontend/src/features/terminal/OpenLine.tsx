/** A line typed in the Terminal, as the button that opens what is known of it. The prompt is only for the eye: the button is named by the line. */
export function OpenLine({ line, onOpen }: { line: string; onOpen: () => void }) {
  return (
    <p className="dx-tm-typed">
      <button type="button" className="dx-tm-open" onClick={onOpen}><span aria-hidden="true">$ </span>{line}</button>
    </p>
  )
}
