export type Theme = 'dark' | 'light'

const KEY = 'pm-theme'

/** ?theme=light picks a theme for this visit without saving it. Otherwise the saved choice, else light. */
export function readTheme(): Theme {
  const asked = new URLSearchParams(window.location.search).get('theme')
  if (asked === 'dark' || asked === 'light') return asked
  try {
    const saved = localStorage.getItem(KEY)
    if (saved === 'dark' || saved === 'light') return saved
  } catch {
    // storage is off: use the default
  }
  return 'light'
}

export function applyTheme(theme: Theme, save = false): void {
  document.documentElement.setAttribute('data-theme', theme)
  if (!save) return
  try {
    localStorage.setItem(KEY, theme)
  } catch {
    // the choice then lasts until the page closes
  }
}
