import { StepCheck } from './StepCheck'

/** Copy this: the check made on a step, and whether it held, in the server's words. */
export function StepCheckSample() {
  return <StepCheck validation={{ check: 'every file was read', ok: false, detail: 'positions_epsilon.csv has no rows.' }} />
}
