import { useQuery } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { pageOver } from '../test/page'
import { ReadingLine } from './ReadingLine'
import { ScreenLoading } from './ScreenLoading'

const parts = (container: HTMLElement) => container.querySelectorAll('[data-placeholder="part"]')

describe('a screen that is read for the first time', () => {
  it('says in a status region what it reads, and shows the shape of the screen: a line for its sentence and a card for each of its first parts', async () => {
    const { container } = render(<ScreenLoading what="The board" />)
    expect(await screen.findByRole('status')).toHaveProperty('textContent', 'Reading The board.')
    expect(container.querySelectorAll('[data-placeholder="sentence"]')).toHaveLength(1)
    expect(parts(container)).toHaveLength(3)
  })

  it('hides the blocks from a screen reader and never says "Loading": the words it says are the status', () => {
    const { container } = render(<ScreenLoading what="The board" />)
    expect(container.querySelector('[data-placeholder="sentence"]')?.closest('[aria-hidden="true"]')).not.toBeNull()
    expect([...parts(container)].every((part) => part.closest('[aria-hidden="true"]') !== null)).toBe(true)
    expect(screen.queryByLabelText('Loading')).toBeNull()
    expect(screen.queryByText(/^Loading/)).toBeNull()
  })
})

/** A part that reads once: it is still being read, or it was read, or it could not be. */
function Part({ read }: { read: () => Promise<object> }) {
  const query = useQuery({ queryKey: ['part'], queryFn: read, retry: false })
  return <ReadingLine query={query} what="the history" />
}

const never = (): Promise<object> => new Promise(() => undefined)

describe('a part that is read for the first time', () => {
  const draw = (read: () => Promise<object>) => render(<Part read={read} />, { wrapper: pageOver({}).wrapper })

  it('says what it reads and holds its place with lines, so the part does not jump when it is read', () => {
    const { container } = draw(never)
    expect(screen.getByText('Reading the history.')).toBeTruthy()
    expect(container.querySelectorAll('[data-placeholder="line"]').length).toBeGreaterThan(1)
  })

  it('draws no line once it is read, and none when it could not be read', async () => {
    const read = draw(() => Promise.resolve({}))
    await vi.waitFor(() => expect(screen.queryByText('Reading the history.')).toBeNull())
    expect(read.container.querySelectorAll('[data-placeholder]')).toHaveLength(0)
    read.unmount()
    const failed = draw(() => Promise.reject(new Error('The log is not there.')))
    expect(await screen.findByText('The history could not be read: The log is not there.')).toBeTruthy()
    expect(failed.container.querySelectorAll('[data-placeholder]')).toHaveLength(0)
  })
})
