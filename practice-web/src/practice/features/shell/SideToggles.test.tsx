import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { SideToggles } from './SideToggles'

const root = document.documentElement

beforeEach(() => {
  localStorage.clear()
  delete root.dataset.rail
  delete root.dataset.info
})
afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  delete root.dataset.rail
  delete root.dataset.info
  localStorage.clear()
})

// Each switch is named by its word, whatever its state: the state is in aria-pressed and in the title.
const rail = () => screen.getByRole('button', { name: 'Chapters' })
const info = () => screen.getByRole('button', { name: 'Info' })
const pressed = (button: HTMLElement) => button.getAttribute('aria-pressed')
const title = (button: HTMLElement) => button.getAttribute('title')

describe('the two switches', () => {
  it('show the chapters and the info to begin with, and set no attribute on the page', () => {
    render(<SideToggles info />)
    expect(rail()).toBeTruthy()
    expect(info()).toBeTruthy()
    expect(root.dataset.rail).toBeUndefined()
    expect(root.dataset.info).toBeUndefined()
    expect(pressed(rail())).toBe('true')   // pressed means the side is showing
    expect(pressed(info())).toBe('true')
  })

  it('are named by one short word each, with no other label, and say what a press does in their titles', () => {
    render(<SideToggles info />)
    expect(rail().textContent).toBe('Chapters')
    expect(info().textContent).toBe('Info')
    expect(rail().hasAttribute('aria-label')).toBe(false)
    expect(info().hasAttribute('aria-label')).toBe(false)
    expect(title(rail())).toBe('Hide chapters')
    expect(title(info())).toBe('Hide info')
    expect(screen.getAllByRole('button').map((b) => b.textContent)).toEqual(['Chapters', 'Info'])   // the chapters first
  })

  it('have a picture each before the word, which is not read out', () => {
    render(<SideToggles info />)
    for (const [button, word] of [[rail(), 'Chapters'], [info(), 'Info']] as const) {
      const picture = button.firstElementChild!
      expect(picture.tagName.toLowerCase()).toBe('svg')
      expect(picture.getAttribute('aria-hidden')).toBe('true')
      expect(button.querySelectorAll('svg')).toHaveLength(1)
      expect(picture.nextElementSibling!.textContent).toBe(word)
      expect(picture.nextElementSibling).toBe(button.lastElementChild)
    }
  })

  it('set the attribute of the chapters to hidden, and say Show chapters in the title, not pressed, when they are pressed', () => {
    render(<SideToggles info />)
    fireEvent.click(rail())
    expect(root.dataset.rail).toBe('hidden')
    expect(rail().textContent).toBe('Chapters')   // the name stays: only the state changes
    expect(title(rail())).toBe('Show chapters')
    expect(pressed(rail())).toBe('false')
    expect(screen.queryByRole('button', { name: /^(Hide|Show) / })).toBeNull()
  })

  it('remove the attribute, and bring the title back, when they are pressed again', () => {
    render(<SideToggles info />)
    fireEvent.click(rail())
    fireEvent.click(rail())
    expect(root.dataset.rail).toBeUndefined()
    expect('rail' in root.dataset).toBe(false)
    expect(title(rail())).toBe('Hide chapters')
    expect(pressed(rail())).toBe('true')
  })

  it('do the same for the info, with an attribute of its own', () => {
    render(<SideToggles info />)
    fireEvent.click(info())
    expect(root.dataset.info).toBe('hidden')
    expect(info().textContent).toBe('Info')
    expect(title(info())).toBe('Show info')
    expect(pressed(info())).toBe('false')
    fireEvent.click(info())
    expect(root.dataset.info).toBeUndefined()
    expect(title(info())).toBe('Hide info')
    expect(pressed(info())).toBe('true')
  })

  it('work apart: hiding one leaves the other as it was', () => {
    render(<SideToggles info />)
    fireEvent.click(rail())
    expect(root.dataset.info).toBeUndefined()
    expect(title(info())).toBe('Hide info')
    expect(pressed(info())).toBe('true')
    fireEvent.click(info())
    fireEvent.click(rail())
    expect(root.dataset.rail).toBeUndefined()
    expect(root.dataset.info).toBe('hidden')
    expect(title(info())).toBe('Show info')
    expect(pressed(info())).toBe('false')
    expect(pressed(rail())).toBe('true')
  })
})

describe('the choice', () => {
  it('is kept in this browser under the name of each side, as hidden or shown', () => {
    render(<SideToggles info />)
    expect(localStorage.getItem('pm-side-rail')).toBe('shown')
    expect(localStorage.getItem('pm-side-info')).toBe('shown')
    fireEvent.click(rail())
    expect(localStorage.getItem('pm-side-rail')).toBe('hidden')
    expect(localStorage.getItem('pm-side-info')).toBe('shown')
    fireEvent.click(info())
    expect(localStorage.getItem('pm-side-info')).toBe('hidden')
    fireEvent.click(rail())
    expect(localStorage.getItem('pm-side-rail')).toBe('shown')
  })

  it('is there when the page is opened again: the side stays hidden, with its attribute and its switch not pressed', () => {
    const first = render(<SideToggles info />)
    fireEvent.click(rail())
    fireEvent.click(info())
    first.unmount()
    delete root.dataset.rail   // a new page starts with none
    delete root.dataset.info
    render(<SideToggles info />)
    expect(root.dataset.rail).toBe('hidden')
    expect(root.dataset.info).toBe('hidden')
    expect(pressed(rail())).toBe('false')
    expect(title(rail())).toBe('Show chapters')
    expect(pressed(info())).toBe('false')
    expect(title(info())).toBe('Show info')
  })

  it('brings back only the side that was hidden', () => {
    localStorage.setItem('pm-side-info', 'hidden')
    localStorage.setItem('pm-side-rail', 'shown')
    render(<SideToggles info />)
    expect(root.dataset.info).toBe('hidden')
    expect(root.dataset.rail).toBeUndefined()
    expect(pressed(rail())).toBe('true')
    expect(title(rail())).toBe('Hide chapters')
    expect(pressed(info())).toBe('false')
    expect(title(info())).toBe('Show info')
  })

  it('shows a side again when a hidden one is shown, and keeps that', () => {
    localStorage.setItem('pm-side-rail', 'hidden')
    const first = render(<SideToggles info />)
    expect(title(rail())).toBe('Show chapters')
    fireEvent.click(rail())
    expect(localStorage.getItem('pm-side-rail')).toBe('shown')
    first.unmount()
    render(<SideToggles info />)
    expect(root.dataset.rail).toBeUndefined()
    expect(pressed(rail())).toBe('true')
    expect(title(rail())).toBe('Hide chapters')
  })

  it('lasts for the visit only, and still switches the side, when the browser will not keep it', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('blocked') })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('blocked') })
    render(<SideToggles info />)
    expect(pressed(rail())).toBe('true')   // nothing could be read: both sides show
    expect(pressed(info())).toBe('true')
    fireEvent.click(rail())
    expect(root.dataset.rail).toBe('hidden')
    expect(pressed(rail())).toBe('false')
    expect(title(rail())).toBe('Show chapters')
    fireEvent.click(rail())
    expect(root.dataset.rail).toBeUndefined()
    expect(pressed(rail())).toBe('true')
  })
})

describe('on a page with no info column', () => {
  it('has no switch for the info, and the switch for the chapters works as on any page', () => {
    render(<SideToggles info={false} />)
    expect(screen.queryByRole('button', { name: 'Info' })).toBeNull()
    expect(screen.getAllByRole('button').map((b) => b.textContent)).toEqual(['Chapters'])
    expect(pressed(rail())).toBe('true')
    expect(title(rail())).toBe('Hide chapters')
    fireEvent.click(rail())
    expect(root.dataset.rail).toBe('hidden')
    expect(localStorage.getItem('pm-side-rail')).toBe('hidden')
    expect(pressed(rail())).toBe('false')
    expect(title(rail())).toBe('Show chapters')
    fireEvent.click(rail())
    expect(root.dataset.rail).toBeUndefined()
    expect(localStorage.getItem('pm-side-rail')).toBe('shown')
  })

  it('keeps the choice made for the info: hidden still sets its attribute, and stays kept as hidden', () => {
    localStorage.setItem('pm-side-info', 'hidden')
    const page = render(<SideToggles info={false} />)
    expect(root.dataset.info).toBe('hidden')
    expect(localStorage.getItem('pm-side-info')).toBe('hidden')
    fireEvent.click(rail())   // the other switch does not touch it
    fireEvent.click(rail())
    expect(root.dataset.info).toBe('hidden')
    expect(localStorage.getItem('pm-side-info')).toBe('hidden')
    page.rerender(<SideToggles info />)   // on to a page that has the column: its switch says the side is hidden
    expect(pressed(info())).toBe('false')
    expect(title(info())).toBe('Show info')
    expect(root.dataset.info).toBe('hidden')
  })

  it('keeps a choice of shown for the info as well, and sets no attribute for it', () => {
    localStorage.setItem('pm-side-info', 'shown')
    const page = render(<SideToggles info={false} />)
    expect(root.dataset.info).toBeUndefined()
    expect(localStorage.getItem('pm-side-info')).toBe('shown')
    page.rerender(<SideToggles info />)
    expect(pressed(info())).toBe('true')
    expect(title(info())).toBe('Hide info')
  })
})
