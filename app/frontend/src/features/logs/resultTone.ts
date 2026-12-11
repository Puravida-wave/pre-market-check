/** How a result word is coloured: the words are the server's, and the colour only helps the eye, the word says it. */
export type Tone = 'good' | 'warn' | 'info' | 'bad' | 'known' | 'plain'

const TONES: ReadonlyMap<string, Tone> = new Map<string, Tone>([
  ['ok', 'good'], ['on time', 'good'], ['allowed', 'good'], ['passed', 'good'], ['completed', 'good'],
  ['discrepancy', 'warn'], ['waiting', 'warn'],
  ['missing evidence', 'info'],
  ['flagged', 'bad'], ['failed', 'bad'], ['blocked', 'bad'],
  ['known explanation', 'known'],
])

/** The tone of a result word. A word the page has no colour for is plain: it is still shown, in the server's words. */
export function toneOf(result: string): Tone {
  return TONES.get(result.toLowerCase()) ?? 'plain'
}
