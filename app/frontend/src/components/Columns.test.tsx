import columns from './columns.css?raw'
import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { declarationsOf } from '../test/css'
import { Columns } from './Columns'

describe('the two columns of a screen: the middle, and a right column beside it', () => {
  it('holds the cards of the middle column, and the cards of the right in a complementary region that a screen reader names', () => {
    render(<Columns label="Who owns the morning" right={<section aria-label="Card on the right" />}><section aria-label="Card in the middle" /></Columns>)
    const right = screen.getByRole('complementary', { name: 'Who owns the morning' })
    expect(within(right).getByRole('region', { name: 'Card on the right' })).toBeTruthy()
    expect(within(right).queryByRole('region', { name: 'Card in the middle' })).toBeNull()
    expect(screen.getByRole('region', { name: 'Card in the middle' })).toBeTruthy()
  })

  it('puts the middle column first in the order a keyboard and a screen reader read, and the right column after it', () => {
    render(<Columns label="Right" right={<p>Right card</p>}><p>Middle card</p></Columns>)
    const [middle, right] = [screen.getByText('Middle card'), screen.getByText('Right card')]
    expect(middle.compareDocumentPosition(right) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('is two columns, the right one 400px, until the page is narrow, and one under the other then', () => {
    expect(declarationsOf(columns, '.dx-columns')?.get('grid-template-columns')).toBe('minmax(0, 1fr) minmax(0, 400px)')
    expect(columns).toMatch(/@media \(max-width: 1100px\)\s*\{\s*\.dx-columns \{ grid-template-columns: minmax\(0, 1fr\); \}/)
  })
})
