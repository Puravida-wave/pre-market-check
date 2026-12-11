import { useWho } from '../who/useWho'
import { LimitNoName } from './LimitNoName'
import { SavedLimitForm, type LimitFormProps } from './SavedLimitForm'

/** Changing a limit takes two steps, and a name: with none saved the form says so and leads to the name form instead. */
export function LimitChangeForm({ limit, change, send, onClose }: LimitFormProps) {
  const { me } = useWho()
  if (me === null) return <LimitNoName label={limit.label} onClose={onClose} />
  return <SavedLimitForm limit={limit} by={me.name} change={change} send={send} onClose={onClose} />
}
