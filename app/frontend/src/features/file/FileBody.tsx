import { ErrorState } from '@shared/ui/ui'
import { useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import { PlaceholderLines } from '../../components/PlaceholderLines'
import { CsvView } from './CsvView'
import { CutHint } from './CutHint'
import { dayFileQuery } from './dayFile'
import type { FileTarget } from './FileViewer'
import { TextView } from './TextView'
import './file.css'

/** Reads one file of the day and shows it: as a table when it is one, as lines when it is text, first saying so when the server sent only
 * its start. */
export function FileBody({ target }: { target: FileTarget }) {
  const file = useQuery(dayFileQuery(useApi(), target.day, target.file))
  if (file.data === undefined) {
    return file.isError
      ? <ErrorState title="This file did not open" message={file.error.message} onRetry={() => void file.refetch()} />
      : <PlaceholderLines lines={8} />
  }
  const shown = file.data
  return (
    <>
      {shown.truncated === true && <CutHint what={shown.kind === 'csv' ? 'rows or columns' : 'lines'} />}
      {shown.kind === 'csv' ? <CsvView file={shown} line={target.line} /> : <TextView lines={shown.lines} line={target.line} />}
    </>
  )
}
