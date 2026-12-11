import { useMemo } from 'react'
import type { RunState, Workflow } from '../../../shared/api/types'
import { buildFlowModel } from './flow/model'
import { RunFlow } from './flow/RunFlow'

interface Props {
  run: RunState | null
  workflow: Workflow
  fileCount: number
  /** The step to mark, when one was asked for. */
  selected: number | null
  /** A step was clicked. The timeline shows it. */
  onSelect: (n: number) => void
}

/** The run as a flow, drawn from the run. */
export function CanvasView({ run, workflow, fileCount, selected, onSelect }: Props) {
  const model = useMemo(() => buildFlowModel(run, workflow, fileCount), [run, workflow, fileCount])
  return <RunFlow model={model} selected={selected} onSelect={onSelect} />
}
