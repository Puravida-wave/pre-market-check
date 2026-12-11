import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { real } from '../test/real'
import { deskStore, labelsThatMay, mayDo, roleLabel, rolesOf, takeDesk } from './desk'
import { rememberName } from './name'

beforeEach(() => {
  sessionStorage.clear()
  deskStore.set({ desk: null, me: null })
})
afterEach(() => deskStore.set({ desk: null, me: null }))

// The desk as the server sent it after two people said who they are: Ana Ruiz, an AOMC analyst, and Tom Baker, an execution trader.
const desk = real.desk.saved

describe('who is at the desk', () => {
  it('has no roles of its own: they are the desk\'s, from the server', () => {
    expect(rolesOf(null)).toEqual({})
    expect(Object.keys(rolesOf(real.desk.empty))).toEqual(['aomc_analyst', 'execution_trader', 'engineer'])
    expect(rolesOf(desk).aomc_analyst!.label).toBe('AOMC analyst')
  })

  it('finds this person by the name typed last, however it is spelt, and nobody when no name was typed', () => {
    takeDesk(desk)
    expect(deskStore.get().me).toBeNull()
    rememberName('  tom   BAKER ')
    takeDesk(desk)
    expect(deskStore.get().me).toMatchObject({ name: 'Tom Baker', role: 'execution_trader', story_at: '07:45' })
  })

  it('says whether the role may decide, true or false, and null when nobody has said who they are', () => {
    expect(mayDo(deskStore.get(), 'approve_drafts')).toBeNull()
    rememberName('Ana Ruiz')
    takeDesk(desk)
    expect(mayDo(deskStore.get(), 'approve_drafts')).toBe(true)
    expect(mayDo(deskStore.get(), 'decide_hold_or_trade')).toBe(false)
    expect(roleLabel(deskStore.get())).toBe('AOMC analyst')
    deskStore.patch({ me: { name: 'Cy', role: 'engineer', codes: true, set_at: '', story_at: '' } })
    expect(mayDo(deskStore.get(), 'approve_drafts')).toBe(false)
    deskStore.patch({ me: { name: 'Di', role: 'a_role_from_the_future', codes: true, set_at: '', story_at: '' } })
    expect(mayDo(deskStore.get(), 'approve_drafts')).toBe(false)
  })

  it('names the role that may decide each thing, in the desk\'s own label', () => {
    expect(labelsThatMay(desk, 'approve_drafts')).toEqual(['AOMC analyst'])
    expect(labelsThatMay(desk, 'decide_hold_or_trade')).toEqual(['Execution trader'])
    expect(labelsThatMay(null, 'approve_drafts')).toEqual([])
  })
})
