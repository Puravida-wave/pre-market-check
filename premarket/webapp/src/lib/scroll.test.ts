import { afterEach, describe, expect, it, vi } from 'vitest'
import { bringIntoView } from './scroll'

afterEach(() => {
  document.body.innerHTML = ''
})

const page = (columnStyle: string) => {
  document.body.innerHTML = `<div class="app"><div class="main-scroll" style="${columnStyle}"><section id="step"></section></div></div>`
  const column = document.querySelector('.main-scroll') as HTMLElement
  const step = document.getElementById('step') as HTMLElement
  column.getBoundingClientRect = () => ({ top: 100 }) as DOMRect
  step.getBoundingClientRect = () => ({ top: 640 }) as DOMRect
  step.scrollIntoView = vi.fn()
  return { column, step }
}

describe('bringing a step into view', () => {
  it('scrolls the column that scrolls, by how far the step is below its top, and leaves the page alone', () => {
    const { column, step } = page('overflow-y: auto')
    column.scrollTop = 50
    bringIntoView(step)
    expect(column.scrollTop).toBe(590)
    expect(step.scrollIntoView).not.toHaveBeenCalled()
  })

  it('lets the page scroll where the column does not, and does nothing without an element', () => {
    const { step } = page('overflow-y: visible')
    bringIntoView(step)
    expect(step.scrollIntoView).toHaveBeenCalledWith({ block: 'start' })
    expect(() => bringIntoView(null)).not.toThrow()
  })
})
