import type { ReactNode } from 'react'

interface TopBarProps {
  /** The app's name. */
  brand: string
  /** Whether the name is the page's heading. It is not in an app whose every screen holds the page's one heading. */
  heading: boolean
  /** One line that names what the page is on. On a narrow window it is cut short, and says all of it on hover. Nothing when the bar names no page. */
  subtitle?: string
  /** The clock in a pill, and what the pill is, read out before it: "The clock of the morning". Nothing for no pill. */
  pill?: { text: string; label: string }
  /** A word the bar's look follows, such as the App's mode. Nothing when the bar has one look. */
  tone?: string
  /** What stands after the pill and before the gap: the places of the page. */
  lead?: ReactNode
  /** The right side of the bar. */
  children: ReactNode
}

/**
 * The bar of both apps: the name, what the page is on, the clock in a pill, and the app's own places and buttons. It stays one row: on a narrow
 * window the line that names the page is cut short first.
 */
export function TopBar({ brand, heading, subtitle, pill, tone, lead, children }: TopBarProps) {
  const Name = heading ? 'h1' : 'p'
  return (
    <header className="top" data-tone={tone}>
      <Name className="brand">{brand}</Name>
      {subtitle !== undefined && <p className="brand-sub" title={subtitle}>{subtitle}</p>}
      {pill && <p className="clock-pill" role="status" aria-label={`${pill.label}: ${pill.text}`}><i aria-hidden="true" />{pill.text}</p>}
      {lead}
      <span className="sp" />
      <div className="top-actions">{children}</div>
    </header>
  )
}
