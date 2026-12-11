import { describe, expect, it } from 'vitest'
import { APPROVE_DRAFTS, DECIDE_HOLD_OR_TRADE } from '@shared/lib/permissions'
import { ANA, ROLES, TOM } from '../../test/meta'
import { askedAbout, findPerson, onlySentence, personMay, whyNotAllowed } from './identity'

const desk = { roles: ROLES }

describe('who is at the page, and what their saved role lets them do', () => {
  it('finds a person by the name said, ignoring the case and the blanks around it, and nobody for a name that was never saved', () => {
    expect(findPerson([ANA, TOM], '  ana ruiz ')?.name).toBe('Ana Ruiz')
    expect([findPerson([ANA, TOM], 'Nobody'), findPerson(null, 'Ana Ruiz'), findPerson([ANA], '')]).toEqual([null, null, null])
  })

  it('lets a person do what the role they saved may, and nothing for a person nobody saved or for roles that could not be read', () => {
    expect([
      personMay(desk, ANA, APPROVE_DRAFTS),
      personMay(desk, ANA, DECIDE_HOLD_OR_TRADE),
      personMay(desk, null, APPROVE_DRAFTS),
      personMay({ roles: null }, ANA, APPROVE_DRAFTS),
    ]).toEqual([true, false, false, false])
  })

  it('names the role that may, in the desk\'s own words, and says when the roles could not be read that nobody may', () => {
    expect(onlySentence(desk, DECIDE_HOLD_OR_TRADE, 'decide hold or trade')).toBe('Only the Execution trader may decide hold or trade.')
    expect(onlySentence({ roles: null }, DECIDE_HOLD_OR_TRADE, 'decide hold or trade'))
      .toBe('The desk could not read its roles, so nobody may decide hold or trade.')
  })

  it('tells a person who may, and who the page thinks they are, or to say who they are first', () => {
    expect(whyNotAllowed(desk, ANA, DECIDE_HOLD_OR_TRADE, 'decide hold or trade'))
      .toBe('Only the Execution trader may decide hold or trade. Ana Ruiz is saved as AOMC analyst.')
    expect(whyNotAllowed(desk, null, DECIDE_HOLD_OR_TRADE, 'decide hold or trade')).toContain('Say who you are first.')
  })
})

describe('what the desk can say of a name that a form asks for', () => {
  it('says a name the desk saved is saved, with the person it found, however the name is spelt', () => {
    expect(askedAbout([ANA, TOM], ' tom  baker ')).toEqual({ kind: 'saved', person: TOM })
  })

  it('says a name the desk did not save is not saved, as it was typed and trimmed', () => {
    expect(askedAbout([ANA, TOM], ' Dana Fox ')).toEqual({ kind: 'unsaved', name: 'Dana Fox' })
  })

  it('says there is no name when the box holds only blanks, whoever is saved', () => {
    expect([askedAbout([ANA], ''), askedAbout([ANA], '   '), askedAbout(null, '')]).toEqual([{ kind: 'blank' }, { kind: 'blank' }, { kind: 'blank' }])
  })

  it('says it cannot tell when the desk could not read its people: a name is never called unsaved on a guess', () => {
    expect(askedAbout(null, 'Ana Ruiz')).toEqual({ kind: 'unread' })
  })
})
