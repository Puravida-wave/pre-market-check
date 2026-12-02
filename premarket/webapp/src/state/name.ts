import { useState } from 'react'

const KEY = 'pm-name'

/** What was typed last, for the case that the browser keeps no storage: it lasts until the page closes. */
let typed = ''

/** The last name the person typed anywhere in the app, in this browser session. Empty before they typed one: no name is ever made up for them. */
export function lastName(): string {
  try {
    return sessionStorage.getItem(KEY) ?? ''
  } catch {
    return typed
  }
}

export function rememberName(name: string): void {
  typed = name
  try {
    sessionStorage.setItem(KEY, name)
  } catch {
    // the name then lasts until the page closes
  }
}

/** A name field's state: it starts with the last name typed anywhere, and what is typed here is the next one. */
export function useName(): [string, (name: string) => void] {
  const [name, setName] = useState(lastName)
  return [name, (next) => { setName(next); rememberName(next) }]
}
