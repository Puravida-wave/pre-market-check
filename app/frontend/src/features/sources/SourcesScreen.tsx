import { plural } from '@shared/lib/format'
import { usePipeline, type Pipeline } from '../../api/pipeline'
import { QueryScreen } from '../../components/QueryScreen'
import { NoRun } from '../tools/NoRun'
import { SourcesTable } from './SourcesTable'

/** The first sentence: how many inputs the run read, counted as the rows the server gave, or the server's own words for a day with no run. */
const sourcesSentence = (pipeline: Pipeline): string => (pipeline.totals === null ? pipeline.where : `The run read ${plural(pipeline.files.length, 'input')}.`)

/**
 * Every input the run read, as GET /pipeline gives its `files`: its name, how it is read, the time it is as of, its rows and its fingerprint. A click
 * opens the rows. A day with no run has no input yet: the server's sentence says so, and the card under it runs the checks.
 */
export function SourcesScreen() {
  const pipeline = usePipeline()
  return (
    <QueryScreen query={pipeline} what="The sources" title="Sources" answer={sourcesSentence}>
      {({ day, files, totals }) => (totals === null ? <NoRun /> : <SourcesTable day={day} files={files} />)}
    </QueryScreen>
  )
}
