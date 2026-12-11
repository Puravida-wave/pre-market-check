// What GET /overview and GET /board answer, built for the tests of this feature, key for key as the server sends them. The practice morning's values are
// those of the recorded answers (app/contract/real/*.overview.json and *.board.json); the typed builders break first when the
// server's document changes.
import type { Board, BoardMarket, Overview } from '../types'
import { aBlocker, newYorkBlocker } from './blockers'
import { aMatrix, counts } from './matrix'

const at = (time: string): string => `2026-11-04T${time}:00Z`

const regions = (): NonNullable<Overview['regions']> => [
  {
    region: 'EU',
    markets: [
      { mic: 'XLON', name: 'London', open_utc: at('08:00'), close_utc: at('16:30'), status: 'not_ready' },
      { mic: 'XETR', name: 'Xetra', open_utc: at('08:00'), close_utc: at('16:30'), status: 'ready_with_exceptions' },
    ],
    counts: counts(
      ['completed', 4], ['discrepancy', 6], ['known_explanation', 0], ['not_yet_due', 0],
      ['not_applicable', 0], ['missing_evidence', 1], ['technical_failure', 0],
    ),
    sentence: "A Critical feed alert is open. It is on the desk's blocking list.",
  },
  {
    region: 'US',
    markets: [{ mic: 'XNAS', name: 'New York', open_utc: at('14:30'), close_utc: at('21:00'), status: 'not_due_yet' }],
    counts: counts(
      ['completed', 2], ['discrepancy', 4], ['known_explanation', 0], ['not_yet_due', 4],
      ['not_applicable', 0], ['missing_evidence', 1], ['technical_failure', 0],
    ),
    sentence: 'Open problems are tracked now and count from 14:30.',
  },
  {
    region: 'APAC',
    markets: [{ mic: 'XTKS', name: 'Tokyo', open_utc: at('00:00'), close_utc: at('06:30'), status: 'closed' }],
    counts: counts(
      ['completed', 5], ['discrepancy', 4], ['known_explanation', 1], ['not_yet_due', 0],
      ['not_applicable', 0], ['missing_evidence', 1], ['technical_failure', 0],
    ),
    sentence: 'For the next session at 00:00.',
  },
]

const clock = (): NonNullable<Overview['clock']> => ({
  from: at('00:00'),
  to: at('21:00'),
  now: at('07:45'),
  as_of: at('07:45'),
  now_minute: 465,
  as_of_minute: 465,
  hours: ([['00', 0], ['03', 180], ['06', 360], ['09', 540], ['12', 720], ['15', 900], ['18', 1080], ['21', 1260]] as const)
    .map(([hour, minute]) => ({ at: at(`${hour}:00`), label: `${hour}:00`, minute })),
  lanes: [
    {
      region: 'EU',
      sessions: [{ mic: 'XLON', open_utc: at('08:00'), close_utc: at('16:30'), open_minute: 480, close_minute: 990 }],
      captures: [{ mic: 'XLON', at: at('07:42'), due_from: at('07:00'), at_minute: 462, due_minute: 420 }],
    },
    {
      region: 'US',
      sessions: [{ mic: 'XNAS', open_utc: at('14:30'), close_utc: at('21:00'), open_minute: 870, close_minute: 1260 }],
      captures: [{ mic: 'XNAS', at: at('14:15'), due_from: at('13:30'), at_minute: 855, due_minute: 810 }],
    },
    { region: 'APAC', sessions: [{ mic: 'XTKS', open_utc: at('00:00'), close_utc: at('06:30'), open_minute: 0, close_minute: 390 }], captures: [] },
  ],
  markets: [
    { mic: 'XLON', state: 'matches', sentence: 'XLON opens at 08:00 Europe/London time, which is 08:00 UTC on 2026-11-04.' },
    { mic: 'XNAS', state: 'differs', sentence: 'XNAS opens at 09:30 America/New_York time, which is 14:30 UTC; trading_hours.csv line 4 says 13:30 UTC.' },
    { mic: 'XTKS', state: 'not_checked', sentence: 'XTKS is not in config/markets.json, so its clock was not checked.' },
  ],
  unzoned: [{ file: 'manual_trades.csv', line: 3, column: 'time', value: '07:31' }],
  unzoned_total: 1,
})

/** The broker whose answer is blank: the other two have answered. */
const UBS_BANK: NonNullable<Overview['borrow']>[number] = {
  bank: 'UBS', state: 'missing_evidence', requested: '42,000,000', approved: null, share: null, limit: 0.85, text: 'Recheck 07:55 · message to UBS',
}

export const aBorrow = (): NonNullable<Overview['borrow']> => [
  {
    bank: 'Goldman Sachs', state: 'completed', requested: '125,000,000', approved: '118,500,000', share: 0.95, limit: 0.85,
    text: 'Approved above the limit.',
  },
  {
    bank: 'J.P. Morgan', state: 'discrepancy', requested: '76,500,000', approved: '61,200,000', share: 0.8, limit: 0.85,
    text: 'Below 0.85 · message to J.P. Morgan',
  },
  UBS_BANK,
]

const run = (): NonNullable<Overview['run']> => ({
  where: 'Step 13 of 16 waits for a person.',
  steps: [
    { n: 1, name: 'Start', who: 'code', status: 'done' },
    { n: 7, name: 'Lead agent', who: 'agent', status: 'done' },
    { n: 13, name: 'Approve the words', who: 'person', status: 'waiting' },
    { n: 15, name: 'Recheck', who: 'code', status: 'idle' },
  ],
  done: 2,
  working: 0,
  waiting: 1,
  failed: 0,
  out_of_date: 0,
  to_come: 1,
})

const waiting = (): NonNullable<Overview['waiting']> => [
  { kind: 'draft', id: 'Platform Support.md', name: 'To Platform Support', sentence: 'London feed · checks passed' },
  { kind: 'market', id: 'XLON', name: 'Hold or trade London', sentence: 'The execution lead decides London, by 08:00.' },
]

const sources = (): NonNullable<Overview['sources']> => [
  { file: 'borrow_check.csv', rows: 5, fingerprint: '9f2c1ab07d3e', read_as: 'snapshot', as_of: '07:45', arrived_at: null },
  { file: 'alerts_check.csv', rows: 5, fingerprint: '41be09c2aa10', read_as: 'snapshot', as_of: '07:45', arrived_at: '07:44' },
]

/** The overview of the practice morning, with what a test changes laid over it. */
export const anOverview = (overview: Partial<Overview> = {}): Overview => ({
  day: 'practice',
  sentence: 'On Wednesday 4 November 2026 every check in the procedure was read for every region as of 07:45: code sets each outcome, the AI explains '
    + 'and a named person decides.',
  at: '07:45',
  as_of: '07:45',
  next_opens: 'London, Xetra 08:00 · New York 14:30',
  regions: regions(),
  clock: clock(),
  matrix: aMatrix(),
  borrow: aBorrow(),
  run: run(),
  waiting: waiting(),
  sources: sources(),
  decisions: [],
  problems: [],
  ...overview,
})

/** What the server says of a day the checks have not run for (409 `no_run`). */
export const NO_RUN = {
  status: 409,
  json: { error: { code: 'no_run', message: 'There is no run for practice yet, so there is nothing for the board to show. Run the checks first.' } },
}

export { aBlocker }

export const london = (market: Partial<BoardMarket> = {}): BoardMarket => ({
  mic: 'XLON', name: 'London', status: 'not_ready', blockers: [aBlocker()], decidable: true, digest: 'digest-xlon-1', ...market,
})

export const xetra = (market: Partial<BoardMarket> = {}): BoardMarket => ({
  mic: 'XETR', name: 'Xetra', status: 'ready_with_exceptions', blockers: [], decidable: true, digest: 'digest-xetr-1', ...market,
})

export const newYork = (market: Partial<BoardMarket> = {}): BoardMarket => ({
  mic: 'XNAS',
  name: 'New York',
  status: 'not_due_yet',
  decidable: false,
  digest: 'digest-xnas-1',
  blockers: [newYorkBlocker()],
  ...market,
})

export const tokyo = (market: Partial<BoardMarket> = {}): BoardMarket => ({
  mic: 'XTKS', name: 'Tokyo', status: 'closed', blockers: [], decidable: false, digest: 'digest-xtks-1', ...market,
})

/** The server's sentence for the practice morning's board: the markets by status in the order of their opens, then the first open. */
export const ANSWER = 'London is not ready; Xetra is ready with exceptions; New York is not due yet; Tokyo is closed. '
  + 'The first open is London and Xetra at 08:00 UTC.'

/** The 07:55 board of the practice morning. */
export const aBoard = (board: Partial<Board> = {}): Board => ({
  at: '07:55',
  answer: ANSWER,
  markets: [london(), xetra(), newYork(), tokyo()],
  borrow: [
    { bank: 'UBS', item_id: '3:UBS', state: 'missing_evidence', text: 'requested 42000000, approved is empty (no response)' },
  ],
  decisions: [],
  agent: { state: 'ran', reason: 'The agent finished and wrote its findings.', at: '2026-11-04T07:53:00Z' },
  problems: [],
  ...board,
})
