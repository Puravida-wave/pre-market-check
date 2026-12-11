// Who is at this page. The desk has no sign-in and the page keeps nothing in the browser: a person says who they are on the name form, the desk saves it
// with PUT /desk, and the page finds that name among the people the desk saved. Reloading the page forgets it, and the page then asks again.
import { capital, roleWords } from '@shared/lib/format'
import { sameName } from '@shared/lib/validation'
import type { Meta, Person } from '../../api/meta'

type Roles = Pick<Meta, 'roles'>

/** The saved person a name belongs to, however it is spelt, or null: a name nobody saved may decide nothing. */
export const findPerson = (people: readonly Person[] | null, name: string): Person | null => (
  people !== null && name.trim() !== '' ? people.find((person) => sameName(person.name, name)) ?? null : null
)

/**
 * What the desk can say of a name that a form asks for: saved (with the person it found), not saved (the name as it was typed), no name at all, or nothing,
 * because the desk could not read its people. A name is never called unsaved on a guess.
 */
export type Asked =
  | { kind: 'saved'; person: Person }
  | { kind: 'unsaved'; name: string }
  | { kind: 'blank' }
  | { kind: 'unread' }

/** What the desk's list of people says of the name in a form's box. The server still decides when the form is sent. */
export function askedAbout(people: readonly Person[] | null, by: string): Asked {
  const name = by.trim()
  if (name === '') return { kind: 'blank' }
  if (people === null) return { kind: 'unread' }
  const person = findPerson(people, name)
  return person === null ? { kind: 'unsaved', name } : { kind: 'saved', person }
}

/**
 * Whether a saved person's role may do this. A person nobody saved, and a desk whose roles could not be read, may do nothing. The server decides
 * again.
 */
export const personMay = (desk: Roles, person: Person | null, permission: string): boolean => (
  Boolean(person && desk.roles?.[person.role]?.may.includes(permission))
)

/** "only the Execution trader may decide hold or trade", without the capital and the stop, to stand inside a longer sentence. */
export function onlyClause(desk: Roles, permission: string, what: string): string {
  if (desk.roles === null) return `the desk could not read its roles, so nobody may ${what}`
  const who = Object.values(desk.roles).filter((role) => role.may.includes(permission)).map((role) => role.label)
  return who.length > 0 ? `only the ${who.join(' or the ')} may ${what}` : `no role may ${what}`
}

/** "Only the Execution trader may decide hold or trade." */
export const onlySentence = (desk: Roles, permission: string, what: string): string => capital(`${onlyClause(desk, permission, what)}.`)

/** Why a person may not decide: who may, and who this page thinks they are. The page says it in words next to the control that is off. */
export function whyNotAllowed(desk: Roles, me: Person | null, permission: string, what: string): string {
  const only = onlySentence(desk, permission, what)
  return me === null ? `${only} Say who you are first.` : `${only} ${me.name} is saved as ${roleWords(me.role, desk.roles)}.`
}

/** The labels of the roles the desk lists for a permission, or null when the desk could not read its roles. */
export function rolesThatMay(desk: Roles, permission: string): string[] | null {
  if (desk.roles === null) return null
  return Object.values(desk.roles).filter((role) => role.may.includes(permission)).map((role) => role.label)
}

/** Who this page thinks the person is, in words: "You're saved as Engineer.", or that they are to say who they are. */
export const youAreSaved = (desk: Roles, me: Person | null): string => (
  me === null ? 'Say who you are first.' : `You're saved as ${roleWords(me.role, desk.roles)}.`
)

/**
 * The one plain line where a control is off because of the person's role: who may, and who this person is saved as. `does` finishes "Only the Execution
 * trader ...": "holds or trades London".
 */
export function roleLine(desk: Roles, me: Person | null, permission: string, does: string): string {
  const who = rolesThatMay(desk, permission)
  if (who === null) return `The desk could not read its roles, so it cannot say who ${does}.`
  const only = who.length === 0 ? `No role ${does}.` : `Only the ${who.join(' or the ')} ${does}.`
  return `${only} ${youAreSaved(desk, me)}`
}
