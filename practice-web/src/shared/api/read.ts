// The edge between the server and the screens. Everything the server sends is `unknown` until a reader here has checked the fields a screen uses.
// A field of the wrong kind is an error in plain words that names it, never a default: a screen must not show a 0 or a blank for something the server got wrong.
import { ApiError, CODE } from './errors'
import { isRecord, type Json } from './json'

/** The one error a reader raises: the server's answer is not what the contract says. It names the field, so a person can tell the engineer. */
export function wrong(where: string, expected: string): never {
  throw new ApiError(502, CODE.badResponse, `The server's answer is not in the shape this page expects: ${where} should be ${expected}.`)
}

export type Reader<T> = (value: unknown, where: string) => T

export const text: Reader<string> = (value, where) => (typeof value === 'string' ? value : wrong(where, 'text'))
export const count: Reader<number> = (value, where) => (typeof value === 'number' && Number.isFinite(value) ? value : wrong(where, 'a number'))
export const flag: Reader<boolean> = (value, where) => (typeof value === 'boolean' ? value : wrong(where, 'true or false'))
export const anything: Reader<unknown> = (value) => value

export function record(value: unknown, where: string): Json {
  return isRecord(value) ? value : wrong(where, 'an object')
}

/** An object that may be missing or null. Anything else that is not an object is an error. */
export const optionalRecord = (value: unknown, where: string): Json | null => (value === null || value === undefined ? null : record(value, where))

/** A value that may be missing or null. A value of any other kind is still an error. */
export const orNull = <T,>(read: Reader<T>): Reader<T | null> => (value, where) => (value === null || value === undefined ? null : read(value, where))

export function listOf<T>(read: Reader<T>): Reader<T[]> {
  return (value, where) => {
    if (!Array.isArray(value)) return wrong(where, 'a list')
    return value.map((entry: unknown, at) => read(entry, `${where}[${at}]`))
  }
}

export function dictOf<T>(read: Reader<T>): Reader<Record<string, T>> {
  return (value, where) => {
    const found = record(value, where)
    return Object.fromEntries(Object.entries(found).map(([key, entry]) => [key, read(entry, `${where}.${key}`)]))
  }
}

/** One of a few words. A word the page has no meaning for is an error, not a guess. It says which word, and that the page may be older than the server: a word the server added is the usual cause. */
export function wordOf<T extends string>(...allowed: readonly T[]): Reader<T> {
  return (value, where) => {
    const found = allowed.find((word) => word === value)
    return found ?? wrong(where, `one of ${allowed.join(', ')}, and it is ${JSON.stringify(value) ?? 'missing'}. This page may be older than the server: reload it`)
  }
}

/** The fields of one object, read one at a time under the path they came from. */
export interface Fields {
  text(key: string): string
  count(key: string): number
  flag(key: string): boolean
  anything(key: string): unknown
  textOrNull(key: string): string | null
  countOrNull(key: string): number | null
  flagOrNull(key: string): boolean | null
  /** A field the contract marks optional: absent or null is undefined. */
  maybeText(key: string): string | undefined
  maybeFlag(key: string): boolean | undefined
  maybeCount(key: string): number | undefined
  texts(key: string): string[]
  list<T>(key: string, read: Reader<T>): T[]
  /** A key the contract names that is null when the part could not be read. The key itself must be there: a key left out is an error, never a null. */
  nullable<T>(key: string, read: Reader<T>): T | null
  dict<T>(key: string, read: Reader<T>): Record<string, T>
  one<T>(key: string, read: Reader<T>): T
  /** A key the contract marks optional: absent or null is null. */
  oneOrNull<T>(key: string, read: Reader<T>): T | null
}

export function fields(value: unknown, where: string): Fields {
  const found = record(value, where)
  const at = (key: string) => `${where}.${key}`
  const absent = (key: string) => found[key] === undefined || found[key] === null
  return {
    text: (key) => text(found[key], at(key)),
    count: (key) => count(found[key], at(key)),
    flag: (key) => flag(found[key], at(key)),
    anything: (key) => found[key],
    textOrNull: (key) => (found[key] === null ? null : text(found[key], at(key))),
    countOrNull: (key) => (found[key] === null ? null : count(found[key], at(key))),
    flagOrNull: (key) => (found[key] === null ? null : flag(found[key], at(key))),
    maybeText: (key) => (absent(key) ? undefined : text(found[key], at(key))),
    maybeFlag: (key) => (absent(key) ? undefined : flag(found[key], at(key))),
    maybeCount: (key) => (absent(key) ? undefined : count(found[key], at(key))),
    texts: (key) => listOf(text)(found[key], at(key)),
    list: (key, read) => listOf(read)(found[key], at(key)),
    nullable: (key, read) => (found[key] === null ? null : read(found[key], at(key))),
    dict: (key, read) => dictOf(read)(found[key], at(key)),
    one: (key, read) => read(found[key], at(key)),
    oneOrNull: (key, read) => (absent(key) ? null : read(found[key], at(key))),
  }
}
