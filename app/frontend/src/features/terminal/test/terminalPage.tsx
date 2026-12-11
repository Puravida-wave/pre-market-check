import { fireEvent, render, screen, within } from '@testing-library/react'
import { useEffect } from 'react'
import { RunStrip } from '../../../app/layout/RunStrip'
import { PanelsProvider } from '../../../app/layout/panels'
import { aControls } from '../../../test/controls'
import { aMeta } from '../../../test/meta'
import { aMorning } from '../../../test/morning'
import { pageOver } from '../../../test/page'
import { aScheduler } from '../../../test/scheduler'
import { useWho } from '../../who/useWho'
import { TerminalPanel } from '../TerminalPanel'
import { aTerminal } from './answers'

/** Says who is at the page, as a person does in the form of the bar: the name is then the one said last. */
function SaysWho({ name }: { name: string }) {
  const { setName } = useWho()
  useEffect(() => setName(name), [name, setName])
  return null
}

type Answers = Parameters<typeof pageOver>[0]
interface Options {
  /** Who says they are at the page: nobody when it is left out. */
  name?: string
  answers?: Answers
  /** The address's query, `?day=best_case`. */
  search?: string
}

/**
 * The page's frame as far as the Terminal needs it: the run strip with its Terminal button, and the panel the frame draws once, over a server that
 * answers what the Terminal may run. The panel is not there until Terminal is pressed.
 */
export function framed({ name, answers, search }: Options = {}) {
  window.history.replaceState(null, '', `/${search ?? ''}#/run`)
  const page = pageOver({
    'GET /api/terminal': { json: aTerminal() },
    'GET /api/meta': { json: aMeta() },
    'GET /api/morning': { json: aMorning() },
    'GET /api/scheduler': { json: aScheduler() },
    'GET /api/controls': { json: aControls() },
    ...answers,
  })
  render(
    <PanelsProvider>
      {name !== undefined && <SaysWho name={name} />}
      <RunStrip />
      <TerminalPanel />
    </PanelsProvider>,
    { wrapper: page.wrapper },
  )
  return page
}

/** The button of the run strip. */
export const stripButton = () => screen.getByRole('button', { name: 'Terminal' })

/** The Terminal opened from the strip, as a person opens it, once it has drawn. */
export async function opened(options: Options = {}) {
  const page = framed(options)
  fireEvent.click(stripButton())
  await screen.findByRole('region', { name: 'Terminal' })
  return page
}

/** The Terminal panel, as it stands at the foot of the page. */
export const dock = () => within(screen.getByRole('region', { name: 'Terminal' }))

/** The one input of the panel. */
export const lineInput = () => dock().getByRole('textbox', { name: 'Type one line' })

/** Send what is on the input line, as Enter does: it submits the form the input is in. */
export function sendLine() {
  const form = lineInput().closest('form')
  if (form === null) throw new Error('The input is not in a form.')
  fireEvent.submit(form)
}

/** Type a line and send it, as a person does: the words, then Enter. */
export function typeLine(line: string) {
  fireEvent.change(lineInput(), { target: { value: line } })
  sendLine()
}

/** What the page sent to the Terminal, as it sent it. */
export const linesSent = (page: ReturnType<typeof framed>) => page.server.sent('POST /api/terminal')
