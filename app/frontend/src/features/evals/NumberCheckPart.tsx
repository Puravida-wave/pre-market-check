import { DataTable } from '../../components/DataTable'
import { Part } from '../../components/Part'
import { NUMBER_CHECK_WORDS } from './evalsWords'
import type { Evals } from './queries'

type Failure = Evals['number_check']['failures'][number]

/** The number check: whether every number the agents wrote was found in the evidence, in the check's own sentence, and each one it could not find. */
export function NumberCheckPart({ check }: { check: Evals['number_check'] }) {
  return (
    <Part title="Number check" note="The cite check of the run: every number in what the agents wrote is looked for in the rows it cites.">
      {check.status === 'none' ? (
        <p>{check.sentence}</p>
      ) : (
        <p>
          <b>The number check {NUMBER_CHECK_WORDS[check.status]}.</b> {check.sentence}
        </p>
      )}
      {check.failures.length > 0 && (
        <DataTable<Failure>
          rows={check.failures}
          keyOf={({ where, message }) => `${where}:${message}`}
          opens={{ title: ({ where }) => where }}
          columns={[
            { head: 'Where', names: true, cell: ({ where }) => where },
            { head: 'What it could not find', cell: ({ message }) => message },
          ]}
        />
      )}
    </Part>
  )
}
