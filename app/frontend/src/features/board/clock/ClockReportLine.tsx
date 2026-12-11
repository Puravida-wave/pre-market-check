import type { ClockReport } from '../types'

const WORD: Record<ClockReport['state'], string> = { matches: 'Clock matches', differs: 'Clock differs', not_checked: 'Clock not checked' }

/** What the market clocks report says of one market, as a badge with its word and the server's sentence beside it. */
export function ClockReportLine({ report }: { report: ClockReport }) {
  return (
    <p className="dx-clock-report" data-state={report.state}>
      <span className="dx-badge" data-clock={report.state}>{WORD[report.state]}</span> {report.sentence}
    </p>
  )
}
