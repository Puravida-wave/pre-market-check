/** The check made on a step of the run: what was checked, whether it held, and the detail, in the server's words. */
export interface StepValidation {
  check: string
  ok: boolean
  detail: string
}

/** What the step checked about itself, and whether it held. A step with no check says nothing. */
export function StepCheck({ validation }: { validation: StepValidation | null | undefined }) {
  if (!validation) return null
  return (
    <p className="step-check small" data-ok={validation.ok}>
      <b>{validation.ok ? 'Checked' : 'Not in order'}:</b> {validation.check}. {validation.detail && <span className="muted">{validation.detail}</span>}
    </p>
  )
}
