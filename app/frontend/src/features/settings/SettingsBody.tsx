import type { Controls } from '../../api/controls'
import { Columns } from '../../components/Columns'
import { DaysTable } from '../../components/DaysTable'
import { LooseProblems } from '../../components/LooseProblems'
import { HarnessPart } from './HarnessPart'
import { JOB_CARD, JobCardPart } from './JobCardPart'
import { LimitsPart } from './LimitsPart'
import { PeoplePart } from './PeoplePart'
import { SandboxPart } from './SandboxPart'
import { SHOWN_PARTS } from './settingsSentence'
import { SwitchPart } from './SwitchPart'

/**
 * The parts of Settings, in the contract's order. In the middle: the limits with Set, the people and their roles, the days, the agent stage with the
 * limits and the cost of a run, and the harness; in sandbox mode, the copy's own tools. In the right column, who owns the morning. A problem no part
 * shows is said at the top.
 */
export function SettingsBody({ controls }: { controls: Controls }) {
  const { problems } = controls
  // A part is said in its own place only when it is null: a problem about a part that was read still reaches the person, at the top.
  const placed = SHOWN_PARTS.filter((part) => controls[part] === null)
  return (
    <>
      <LooseProblems problems={problems} shown={placed} />
      <Columns label={JOB_CARD} right={<JobCardPart card={controls.job_card} problems={problems} />}>
        <LimitsPart limits={controls.limits} problems={problems} />
        <PeoplePart roles={controls.roles} people={controls.people} problems={problems} />
        <DaysTable />
        <SwitchPart controls={controls} />
        <HarnessPart harness={controls.harness} problems={problems} />
        <SandboxPart />
      </Columns>
    </>
  )
}
