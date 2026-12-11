import type { Controls } from '../../api/controls'
import { Part } from '../../components/Part'
import { Unread } from '../../components/Unread'
import { RunLimitLine } from '../../components/RunLimitLine'
import { SpendLines } from './SpendLines'

/** The switch and the limits of a run: whether the agent stage is on and why, what a run is allowed, and what the runs have cost. */
export function SwitchPart({ controls }: { controls: Controls }) {
  const { agent_stage: stage, run_limits: limits, spend, problems } = controls
  const budget = spend === null ? null : spend.budget_per_run_usd
  return (
    <Part title="The switch and the limits of a run">
      {stage === null
        ? <Unread part="agent_stage" problems={problems} />
        : <p><b>The agent stage is {stage.enabled ? 'on' : 'off'}.</b> {stage.reason}</p>}
      {limits === null ? <Unread part="run_limits" problems={problems} /> : <RunLimitLine limits={limits} budget={budget} />}
      {spend === null ? <Unread part="spend" problems={problems} /> : <SpendLines spend={spend} limits={limits} />}
    </Part>
  )
}
