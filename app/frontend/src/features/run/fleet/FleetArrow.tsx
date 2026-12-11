/** The way the flow goes, from one stage to the next: an arrow drawn in the text's own colour, which a screen reader does not read. */
export function FleetArrow({ up = false }: { up?: boolean }) {
  return (
    <svg className="dx-fleet-arrow" data-up={up || undefined} viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">
      <path d="M12 4v14M6 13l6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}
