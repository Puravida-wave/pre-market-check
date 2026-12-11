import type { ReactNode } from 'react'

interface MorningStepProps {
  name: string
  /** Where the step stands, in words. */
  status: ReactNode
  /** The step's one action, when it has one. */
  action?: ReactNode
  /** Whether a person is at this step now: it is marked with the one accent, and says "Now" in words. */
  now: boolean
  children?: ReactNode
}

/** One step of the morning: its name, where it stands, its one action, and what more it says. The step a person is at is marked, in words and in the accent. */
export function MorningStep({ name, status, action, now, children }: MorningStepProps) {
  return (
    <li className="dx-step" data-now={now ? 'true' : undefined} aria-current={now ? 'step' : undefined}>
      <div className="dx-step-head">
        <b className="dx-step-name">{name}</b>
        {now && <span className="dx-step-now">Now</span>}
      </div>
      <div className="dx-step-body">
        <p className="dx-step-status">{status}</p>
        {action !== undefined && <div className="dx-step-action">{action}</div>}
      </div>
      {children}
    </li>
  )
}
