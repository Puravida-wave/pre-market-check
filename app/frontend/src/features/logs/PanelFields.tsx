import type { LogRow } from '../../api/logs'
import { Said } from '../../components/Said'
import { detailWords, rowWhen } from '../../lib/logRows'
import { PanelField } from './PanelField'

/**
 * The box of the panel: when (with its date when the rows are of more than one), who, the action, its target, what the guard said, its receipt and where
 * it was used.
 */
export function PanelFields({ row, dated }: { row: LogRow; dated: boolean }) {
  return (
    <dl className="dx-lg-fields">
      <PanelField label="When" words={<Said words={rowWhen(row.at, dated)} />} />
      <PanelField label="Who" words={<Said words={row.who} />} />
      <PanelField label="Action" words={<Said words={detailWords(row, 'action')} />} />
      <PanelField label="Target" words={<Said words={detailWords(row, 'target')} />} />
      <PanelField label="Guard" words={<Said words={detailWords(row, 'guard')} />} />
      <PanelField label="Receipt" words={<Said words={detailWords(row, 'receipt')} />} />
      <PanelField label="Used in" words={<Said words={detailWords(row, 'used_in')} />} />
    </dl>
  )
}
