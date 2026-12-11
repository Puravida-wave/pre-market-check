import type { CheckItem, Market, RunState } from '../../shared/api/types'
import { CITY_OF_MIC } from '../../shared/lib/clock'
import { cellOf, itemOf, rowOf, rowsOf } from './evidence'

export const marketOfMic = (run: RunState | null, mic: string): Market | undefined => run?.markets.find((m) => m.mic === mic)

export const cityOf = (mic: string): string => CITY_OF_MIC[mic] ?? mic

/** What a market is called on the desk: its city, or Xetra for XETR. */
export const marketName = (mic: string): string => (mic === 'XETR' ? 'Xetra' : cityOf(mic))

/** The market an engine serves: the first of its exchanges that the run knows. */
export function marketOfEngine(run: RunState | null, engine: CheckItem | undefined): Market | undefined {
  const exchanges = cellOf(rowOf(engine, 'iota_engines.csv'), 'exchange_ids').split(';')
  return exchanges.map((mic) => marketOfMic(run, mic)).find((m) => m !== undefined)
}

/** The services of an engine that are not running, such as "order-router". */
export const downServices = (engine: CheckItem | undefined): string[] =>
  rowsOf(engine, 'iota_services.csv').filter((r) => cellOf(r, 'is_running').toLowerCase() === 'false').map((r) => cellOf(r, 'service'))

/** "US" from an engine called iota-us-primary. */
export const regionOfEngine = (engine: CheckItem | undefined): string => /^iota-([a-z]+)-/.exec(cellOf(rowOf(engine, 'iota_engines.csv'), 'engine'))?.[1]?.toUpperCase() ?? ''

/** The engine item that serves an exchange: the one whose exchanges name it. */
export function engineOfMic(run: RunState | null, mic: string): CheckItem | undefined {
  return (run?.checks.find((c) => c.check_id === '10')?.items ?? []).find((i) => cellOf(rowOf(i, 'iota_engines.csv'), 'exchange_ids').split(';').includes(mic))
}

/** The engine's own item by its name, such as ENG-003. */
export const engineNamed = (run: RunState | null, name: string): CheckItem | undefined => itemOf(run, `10:${name}`)
