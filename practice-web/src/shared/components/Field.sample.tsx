import { Field } from './FormParts'

/** Copy this: a field with a real label, so that a screen reader names it. The function is given the id to put on the input. */
export function FieldSample() {
  return <Field label="Heartbeat limit, in minutes">{(id) => <input id={id} className="input" defaultValue="0.5" />}</Field>
}
