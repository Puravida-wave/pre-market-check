import { memo } from 'react'
import type { StateId, StepStatus } from '../api/types'
import { STATE_LABEL, STATE_MEANING, isStateId } from '../lib/states'
import { STATUS_LABEL } from '../lib/steps'
import { Icon, type IconName } from '../ui/Icon'

export const STATE_ICON: Record<StateId, IconName> = {
  completed: 'check-circle',
  discrepancy: 'alert',
  known_explanation: 'info',
  not_yet_due: 'clock',
  not_applicable: 'slash',
  missing_evidence: 'question',
  technical_failure: 'octagon',
}

/** A state is always a label with a shape. Colour only backs it up. */
export const StatePill = memo(function StatePill({ state, count, title }: { state: string; count?: number; title?: string }) {
  if (!isStateId(state)) return <span className="chip">{state.replace(/_/g, ' ')}</span>
  return (
    <span className="state" data-s={state} title={title ?? STATE_MEANING[state]}>
      <Icon name={STATE_ICON[state]} />
      <span className="state-label">{STATE_LABEL[state]}</span>
      {count !== undefined && <span className="state-count">{count}</span>}
    </span>
  )
})

const STATUS_ICON: Record<StepStatus, IconName> = {
  idle: 'circle-dashed',
  active: 'refresh',
  done: 'check-circle',
  waiting: 'clock',
  failed: 'x-circle',
  out_of_date: 'refresh',
}

export const StatusBadge = memo(function StatusBadge({ status }: { status: StepStatus }) {
  return (
    <span className="status" data-status={status}>
      <Icon name={STATUS_ICON[status]} />
      {STATUS_LABEL[status]}
    </span>
  )
})

export function Spinner() {
  return <span className="spinner" aria-hidden="true" />
}
