import { EmptyWord } from './EmptyWord'

/** What a cell holds, as it arrived. An empty cell is the word "empty". */
export function CellValue({ value }: { value: string | undefined }) {
  return value === undefined || value === '' ? <EmptyWord /> : <>{value}</>
}
