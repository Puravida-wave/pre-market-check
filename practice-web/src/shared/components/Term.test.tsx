import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { GLOSSARY } from '../lib/glossary'
import { Glossed, Labelled, Term } from './Term'

afterEach(cleanup)

const entryNamed = (id: string) => GLOSSARY.find((e) => e.id === id)

const word = (name: string) => screen.getByRole('button', { name })

describe('a term with a meaning', () => {
  it('is a button that can take the keyboard focus, and says nothing until it is asked', () => {
    render(<Term entry={entryNamed('missing-evidence')!} />)
    expect(word('Missing evidence').tagName).toBe('BUTTON')
    expect(screen.queryByRole('tooltip')).toBeNull()
    expect(word('Missing evidence').getAttribute('aria-describedby')).toBeNull()
  })

  it('shows its meaning on hover, on focus and on a press, and a screen reader hears it', () => {
    render(<Term entry={entryNamed('hook')!}>hook</Term>)
    fireEvent.mouseEnter(word('hook').parentElement!)
    expect(screen.getByRole('tooltip').textContent).toContain('A small program that Claude Code runs before every action')
    expect(word('hook').getAttribute('aria-describedby')).toBe(screen.getByRole('tooltip').id)
    fireEvent.mouseLeave(word('hook').parentElement!)
    expect(screen.queryByRole('tooltip')).toBeNull()
    fireEvent.focus(word('hook'))
    expect(screen.getByRole('tooltip')).toBeTruthy()
    fireEvent.blur(word('hook'))
    expect(screen.queryByRole('tooltip')).toBeNull()
    fireEvent.click(word('hook'))   // a tap on a screen with no pointer to rest on a word
    expect(word('hook').getAttribute('aria-expanded')).toBe('true')
    fireEvent.mouseLeave(word('hook').parentElement!)
    expect(screen.getByRole('tooltip')).toBeTruthy()
    fireEvent.click(word('hook'))
    expect(screen.queryByRole('tooltip')).toBeNull()
  })

  it('goes away on Escape, and when something else is pressed', () => {
    render(<><Term entry={entryNamed('helper')!}>helper</Term><p>elsewhere</p></>)
    fireEvent.click(word('helper'))
    expect(screen.getByRole('tooltip')).toBeTruthy()
    act(() => { fireEvent.keyDown(document, { key: 'Escape' }) })
    expect(screen.queryByRole('tooltip')).toBeNull()
    fireEvent.click(word('helper'))
    act(() => { fireEvent.pointerDown(screen.getByText('elsewhere')) })
    expect(screen.queryByRole('tooltip')).toBeNull()
    fireEvent.click(word('helper'))
    act(() => { fireEvent.pointerDown(screen.getByRole('tooltip')) })   // a press inside the meaning keeps it
    expect(screen.getByRole('tooltip')).toBeTruthy()
  })
})

describe('a text with terms in it', () => {
  it('marks each term the first time, as a button, and keeps the rest of the words', () => {
    render(<p>{<Glossed text="Run the number check. The number check opens each file, and an answer key is written first." />}</p>)
    expect(screen.getAllByRole('button').map((b) => b.textContent)).toEqual(['number check', 'answer key'])
    expect(document.querySelector('p')!.textContent).toBe('Run the number check. The number check opens each file, and an answer key is written first.')
  })

  it('gives the meaning of a status chip when its label is a word of the glossary, and only then', () => {
    render(<><span><Labelled label="Not yet due" /></span><span><Labelled label="Completed" /></span></>)
    expect(screen.getAllByRole('button')).toHaveLength(1)
    expect(word('Not yet due')).toBeTruthy()
    expect(screen.getByText('Completed').tagName).toBe('SPAN')
  })
})
