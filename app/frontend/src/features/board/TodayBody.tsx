import { FreshnessLine } from '../../components/FreshnessLine'
import { LooseProblems } from '../../components/LooseProblems'
import { Unread } from '../../components/Unread'
import { RunChecksButton } from '../tools/RunChecksButton'
import { ToolProgress } from '../tools/ToolProgress'
import { ResultsHost } from './checks/ResultsHost'
import { ClockPart } from './clock/ClockPart'
import { MarketsPart } from './markets/MarketsPart'
import { YourMorning } from './morning/YourMorning'
import type { Board } from './types'
import { WithOverview } from './WithOverview'
import './today.css'

/** The parts of the overview that Today says in their own place when the server could not read them: the markets, their checks and the clock. */
const SAID_IN_PLACE = ['regions', 'matrix', 'clock']

/**
 * Today under its sentence, top to bottom: how fresh the data is with the button that runs the checks, your morning (four steps, each with where it
 * stands and its one action), one table of the markets, and today on each market's clock. What the server could not read of a part is said in the
 * part's place, and a part no place shows is said above the table, in the server's sentence, with the part named: nothing the server could not
 * read is lost. The others are still drawn.
 */
export function TodayBody({ board }: { board: Board }) {
  return (
    <ResultsHost>
      <div className="dx-today">
        <div className="dx-fresh">
          <FreshnessLine />
          <RunChecksButton />
        </div>
        <ToolProgress tools={['checks']} />
        <YourMorning board={board} />
        <WithOverview>
          {(overview) => (
            <>
              <LooseProblems problems={[...board.problems, ...overview.problems]} shown={SAID_IN_PLACE} />
              <MarketsPart board={board} overview={overview} />
              {overview.clock === null
                ? <Unread part="clock" problems={overview.problems} />
                : <ClockPart clock={overview.clock} regions={overview.regions} problems={overview.problems} />}
            </>
          )}
        </WithOverview>
      </div>
    </ResultsHost>
  )
}
