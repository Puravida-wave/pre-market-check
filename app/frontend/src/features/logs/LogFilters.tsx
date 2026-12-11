import { WhoMark } from '../../components/WhoMark'
import { FILTERS, type Filter } from './narrow'

const SEARCH = 'Search rows, IDs or people'

interface LogFiltersProps {
  filter: Filter
  onFilter: (filter: Filter) => void
  query: string
  onQuery: (query: string) => void
  /** How many rows the buttons and the search leave, and how many the server gave: the page counts the rows it shows and nothing else. */
  shown: number
  given: number
}

/**
 * The row above the table: the buttons that narrow it (one is pressed), the key to the three marks of the Who column, the search box, and how many rows
 * are left. The buttons are a row, never a menu.
 */
export function LogFilters({ filter, onFilter, query, onQuery, shown, given }: LogFiltersProps) {
  return (
    <div className="dx-lg-filters">
      <div className="dx-lg-tabs" role="group" aria-label="Show">
        {FILTERS.map((one) => (
          <button key={one.id} type="button" className="dx-lg-tab" aria-pressed={filter === one.id} onClick={() => onFilter(one.id)}>{one.label}</button>
        ))}
      </div>
      <p className="dx-lg-key">
        <span>Who</span>
        <WhoMark who="code" />
        <WhoMark who="agent" />
        <WhoMark who="person" />
      </p>
      <input
        type="search"
        className="input dx-lg-search"
        aria-label={SEARCH}
        placeholder={SEARCH}
        autoComplete="off"
        value={query}
        onChange={(event) => onQuery(event.target.value)}
      />
      <p className="dx-lg-count" role="status">{shown} of {given} rows</p>
    </div>
  )
}
