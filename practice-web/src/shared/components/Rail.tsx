import { Fragment, type ReactNode } from 'react'

/** One entry of the list down the left: a chapter of the workshop, or a step of the run. */
export interface RailEntry {
  /** What tells this entry from the others. */
  key: string
  n: number
  name: string
  href: string
  /** The page shows this entry. */
  current: boolean
  /** The one entry to look at next, such as the step at work. It is marked by a word in `more`, never by colour alone. */
  marked?: boolean
  /** What else the entry says after its name: who does it and where it stands. */
  more?: ReactNode
}

/** A heading of the list and the entries under it. */
export interface RailGroup {
  label: string
  entries: RailEntry[]
}

interface RailProps {
  /** What the side is, read out: "The workshop". */
  label: string
  /** What the list is, read out: "The morning". */
  listLabel: string
  groups: RailGroup[]
  /** Inside the list's navigation, after the groups: the picker a narrow window shows in place of the list. */
  picker?: ReactNode
  /** Under the list. */
  below?: ReactNode
  /** At the foot of the side. */
  foot: ReactNode
}

const current = (on: boolean) => (on ? ('page' as const) : undefined)

/** The numbered list down the left of both apps, under its headings, with what sits under it and at its foot. */
export function Rail({ label, listLabel, groups, picker, below, foot }: RailProps) {
  return (
    <aside className="rail" aria-label={label}>
      <nav aria-label={listLabel}>
        {groups.map((group) => (
          <Fragment key={group.label}>
            <p className="rail-label">{group.label}</p>
            <ol className="rail-list">
              {group.entries.map((entry) => (
                <li key={entry.key} data-marked={entry.marked || undefined}>
                  <a href={entry.href} aria-current={current(entry.current)} className="rail-link">
                    <span className="rail-n" aria-hidden="true">{entry.n}</span>
                    <span>{entry.name}</span>
                    {entry.more}
                  </a>
                </li>
              ))}
            </ol>
          </Fragment>
        ))}
        {picker}
      </nav>
      {below}
      <div className="rail-foot">{foot}</div>
    </aside>
  )
}
