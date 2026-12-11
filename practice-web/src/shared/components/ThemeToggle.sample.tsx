import { ThemeToggle } from './ThemeToggle'

/** Copy this: the switch between the light theme and the dark one. It keeps nothing in the browser, so the next visit starts light again. */
export function ThemeToggleSample() {
  return <ThemeToggle read={() => 'light'} keep={false} />
}
