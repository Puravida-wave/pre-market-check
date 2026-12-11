import { fireEvent, screen, within } from '@testing-library/react'
import { aScheduler } from '../../../test/scheduler'
import { aChecksRun, aRecheckStarted, anAgentsStarted } from '../../tools/test/answers'
import { part } from '../../../test/screen'
import type { showing } from './runPage'

/** What the server answers when a tool is started: each tool's own answer. */
export const TOOLS = {
  'POST /api/checks': { json: aChecksRun() },
  'POST /api/agents': { json: anAgentsStarted() },
  'POST /api/agents/stop': { json: { ok: true } },
  'POST /api/recheck': { json: aRecheckStarted() },
  'POST /api/scheduler/start': { json: aScheduler({ running: true, ours: true }) },
  'POST /api/scheduler/stop': { json: aScheduler() },
}

type Page = Awaited<ReturnType<typeof showing>>

/** The bodies the page sent to this path, in order. */
export const sentTo = (page: Page, path: string) => {
  const sent = page.server.seen.filter((one) => one.method === 'POST' && one.url.split('?')[0] === path)
  return sent.map((one) => one.body)
}

/** A button of a card. */
export const button = (card: string, name: string) => part(card).getByRole('button', { name })

/** Press a button of a card, say who is at the dialog it opens, and press the dialog's own main button. */
export async function pressThrough(card: string, opens: string, title: string, action: string, by = 'Ana Ruiz') {
  fireEvent.click(button(card, opens))
  const dialog = within(await screen.findByRole('dialog', { name: title }))
  fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: by } })
  fireEvent.click(dialog.getByRole('button', { name: action }))
  return dialog
}
