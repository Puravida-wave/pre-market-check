import { queryOptions } from '@tanstack/react-query'
import type { Api } from '../../api/api'
import { deskKey } from '../../api/keys'
import type { Schema } from '../../api/types'

export type DayFile = Schema<'DayFile'>
export type CsvFile = Schema<'CsvFile'>

/** GET /days/{day}/file: one input file of the day, as a table with line numbers or as lines of text. An empty cell is empty, never a zero. */
export function dayFileQuery(api: Api, day: string, path: string) {
  return queryOptions({
    queryKey: deskKey('file', day, path),
    queryFn: ({ signal }) => api.get('/api/days/{day}/file', { params: { day }, query: { path }, signal }),
  })
}
