import type { ITerminalOptions, ITheme } from '@xterm/xterm'

/** The tokens that colour the terminal, by the name xterm gives each colour. Both themes define every one of them. */
export const THEME_TOKENS = {
  background: '--term-bg',
  foreground: '--term-fg',
  cursor: '--term-cursor',
  cursorAccent: '--term-cursor-ink',
  selectionBackground: '--term-selection',
  black: '--term-black',
  red: '--term-red',
  green: '--term-green',
  yellow: '--term-yellow',
  blue: '--term-blue',
  magenta: '--term-magenta',
  cyan: '--term-cyan',
  white: '--term-white',
  brightBlack: '--term-bright-black',
  brightRed: '--term-bright-red',
  brightGreen: '--term-bright-green',
  brightYellow: '--term-bright-yellow',
  brightBlue: '--term-bright-blue',
  brightMagenta: '--term-bright-magenta',
  brightCyan: '--term-bright-cyan',
  brightWhite: '--term-bright-white',
} as const satisfies Record<string, string>

/** The xterm colours, read from the design tokens. A name that is not set is left out, so xterm keeps its own. */
export function terminalTheme(read: (token: string) => string): ITheme {
  const theme: Record<string, string> = {}
  for (const [name, token] of Object.entries(THEME_TOKENS)) {
    const value = read(token).trim()
    if (value) theme[name] = value
  }
  return theme as ITheme
}

/** The type and colours of the terminal as the page has them now, in the light or the dark theme. */
export function terminalLook(): Pick<ITerminalOptions, 'fontFamily' | 'fontSize' | 'lineHeight' | 'theme'> {
  const css = getComputedStyle(document.documentElement)
  const read = (token: string) => css.getPropertyValue(token)
  return {
    fontFamily: read('--font-mono').trim(),
    fontSize: parseFloat(read('--term-font-size')) || 13,
    lineHeight: parseFloat(read('--term-line-height')) || 1.3,
    theme: terminalTheme(read),
  }
}
