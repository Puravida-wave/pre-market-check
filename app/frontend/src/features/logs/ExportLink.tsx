/**
 * Export for audit: the day's log as the server writes it, one row to a line, to download. It is a link, so the browser fetches the file and the page
 * reads none of it and keeps none of it. With no day in the address the server means the day the desk opened on.
 */
export function ExportLink({ day }: { day: string | undefined }) {
  const href = day === undefined ? '/api/logs/export' : `/api/logs/export?day=${encodeURIComponent(day)}`
  return <a className="btn dx-lg-export" href={href} download>Export for audit</a>
}
