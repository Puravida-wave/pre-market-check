import { useState } from 'react'
import { usePanels } from '../../app/layout/panels'
import type { PipelineStep } from '../../api/pipeline'
import { DetailPanel } from '../../components/DetailPanel'
import { StepOutputDialog } from '../../components/StepOutputDialog'
import { AgentsDialogs } from '../tools/AgentsDialogs'
import type { AgentsAsk } from '../tools/RunAgentsButton'
import { StepsOfRun } from './StepsOfRun'
import './runSteps.css'

/**
 * The steps of the run, in a panel from the right over any screen. It stands once, in the page's frame, and is open when the page's panels say so: the
 * strip's Run steps asks for it, and it closes itself through the same place, with its × or Escape. It keeps the keyboard
 * inside while open. A click on a step closes the panel and opens that step's output in a dialog, and so does Run the agents or Stop on the lead's
 * step: a dialog never opens inside another, so both dialogs are drawn here, outside the panel's own words.
 */
export function RunStepsPanel() {
  const { steps: open, closeSteps } = usePanels()
  const [step, setStep] = useState<PipelineStep | null>(null)
  const [asked, setAsked] = useState<AgentsAsk | null>(null)
  return (
    <>
      <DetailPanel open={open} onClose={closeSteps} title="Run steps">
        {open && <StepsOfRun onPick={(picked) => { setStep(picked); closeSteps() }} onAsk={(ask) => { setAsked(ask); closeSteps() }} onLeave={closeSteps} />}
      </DetailPanel>
      <StepOutputDialog step={step} onClose={() => setStep(null)} />
      <AgentsDialogs asked={asked} onClose={() => setAsked(null)} />
    </>
  )
}
