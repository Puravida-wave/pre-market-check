import { describe, expect, it } from 'vitest'
import { MORNING } from '../../test/logRows'
import { main, showing } from './test/logsPage'

describe('Logs: Export for audit', () => {
  it("is a link that downloads the day's log as the server writes it, for the day that is open", async () => {
    await showing(MORNING, { search: '?day=best_case' })
    const link = main().getByRole('link', { name: 'Export for audit' })
    expect(link.getAttribute('href')).toBe('/api/logs/export?day=best_case')
    expect(link.hasAttribute('download')).toBe(true)
  })

  it('asks for the day the desk opened on when the address names none', async () => {
    await showing(MORNING)
    expect(main().getByRole('link', { name: 'Export for audit' }).getAttribute('href')).toBe('/api/logs/export')
  })

  it('reads nothing of the file and sends nothing: the browser fetches it', async () => {
    const page = await showing(MORNING)
    expect(page.server.asked().some((asked) => asked.includes('/api/logs/export'))).toBe(false)
  })
})
