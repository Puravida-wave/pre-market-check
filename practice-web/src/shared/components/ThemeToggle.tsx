import { useState } from 'react'
import { Icon } from '../ui/Icon'
import { applyTheme, type Theme } from '../lib/theme'

interface ThemeToggleProps {
  /** The theme the page starts the switch on. */
  read: () => Theme
  /** Whether the choice is kept in this browser for the next visit. An app that stores nothing in the browser keeps it for this page only. */
  keep: boolean
}

/** The switch between the light theme and the dark one. Its name says what it switches to. */
export function ThemeToggle({ read, keep }: ThemeToggleProps) {
  const [theme, setTheme] = useState<Theme>(read)
  const next: Theme = theme === 'dark' ? 'light' : 'dark'
  return (
    <button
      type="button"
      className="btn btn-ghost btn-sm"
      aria-label={`Switch to the ${next} theme`}
      title={`Switch to the ${next} theme`}
      onClick={() => {
        applyTheme(next, keep)
        setTheme(next)
      }}
    >
      <Icon name={theme === 'dark' ? 'sun' : 'moon'} />
    </button>
  )
}
