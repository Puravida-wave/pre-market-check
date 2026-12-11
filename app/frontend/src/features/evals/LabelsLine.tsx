import { formatUtc } from '@shared/lib/format'
import { DataTable } from '../../components/DataTable'
import { NOT_RECORDED } from '../../components/NotRecorded'
import type { Evals } from './queries'

type Labels = NonNullable<NonNullable<Evals['judge']>['labels']>
type Mark = Labels['marks'][number]

/** The agreement as the server measured it, in its own figure: none yet, or one it could not tell, is "not recorded", never 0. */
const agreementWords = (agreement: Labels['agreement']): string => {
  if (agreement === null || agreement.overall_agreement === null) return NOT_RECORDED
  return String(agreement.overall_agreement)
}

/**
 * The marks people gave the drafts, the latest for each draft and question, and how far the grader agrees with them, as the server measured it and said
 * why when it is too soon to trust. With no mark yet, the command that records one.
 */
export function LabelsLine({ labels, day }: { labels: Labels | null; day: string }) {
  if (labels === null) {
    const command = `./pm judge label ${day} <draft> <criterion> pass|fail --by <name>`
    return (
      <p>
        Nobody has labelled a mark yet. To record a disagreement, a person runs <code>{command}</code>.
      </p>
    )
  }
  return (
    <>
      <p>Agreement between people and the grader: {agreementWords(labels.agreement)}.</p>
      {labels.agreement?.reason && <p className="dx-note">{labels.agreement.reason}</p>}
      <DataTable<Mark>
        rows={labels.marks}
        keyOf={(mark) => `${mark.draft}:${mark.criterion}`}
        opens={{ title: (mark) => `${mark.draft}: ${mark.criterion}` }}
        columns={[
          { head: 'Draft', names: true, cell: (mark) => mark.draft },
          { head: 'Question', cell: (mark) => mark.criterion },
          { head: 'A person said', cell: (mark) => mark.label },
          { head: 'By', cell: (mark) => mark.by },
          { head: 'When', cell: (mark) => formatUtc(mark.at) },
          { head: 'Note', cell: (mark) => mark.note },
        ]}
      />
    </>
  )
}
