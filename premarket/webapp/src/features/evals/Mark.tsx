import { Icon, type IconName } from '../../components/Icon'

type MarkKind = 'pass' | 'fail' | 'info'

const LOOK: Record<MarkKind, { icon: IconName; word: string }> = {
  pass: { icon: 'check-circle', word: 'Pass' },
  fail: { icon: 'x-circle', word: 'Fail' },
  info: { icon: 'info', word: 'Info' },
}

/** A pass, a fail, or information only (`null`): a tinted tag with a shape and a word. Information is never a pass and never a fail. */
export const markOf = (passed: boolean | null): MarkKind => (passed === true ? 'pass' : passed === false ? 'fail' : 'info')

export function Mark({ passed }: { passed: boolean | null }) {
  const kind = markOf(passed)
  return (
    <span className="mk" data-v={kind} title={kind === 'info' ? 'For information only. It is neither a pass nor a fail.' : undefined}>
      <Icon name={LOOK[kind].icon} size={13} />{LOOK[kind].word}
    </span>
  )
}
