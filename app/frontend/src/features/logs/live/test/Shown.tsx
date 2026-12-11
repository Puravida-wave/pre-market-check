import { usePanels } from '../../../../app/layout/panels'

/** What the page's panels say is open, in words, for a test that stands the live log on its own: the panels themselves are drawn by the page's frame. */
export function Shown() {
  const { processes } = usePanels()
  return <output aria-label="The Processes panel">{processes === null ? 'closed' : (processes.id ?? 'the list')}</output>
}
