/** What a person chose in this browser, kept between visits. Without storage a choice lasts until the page closes. */
export function stored(key: string): string | null {
  try {
    return localStorage.getItem(key)
  } catch {
    return null
  }
}

export function keep(key: string, value: string): void {
  try {
    localStorage.setItem(key, value)
  } catch {
    // the choice then lasts until the page closes
  }
}
