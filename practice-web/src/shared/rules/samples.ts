import { parse, type Parsed } from './syntax'

const HEADER = /^\/\/\/\/ (\S+)$/

/**
 * A sample of source as a rule's own test writes it. It may stand for several files: each begins with a line `//// path/from/src/practice/Page.tsx`.
 * A sample with no such line is one file, `sample.tsx`. The header lines are not part of the files, so the first line of a file is line 1.
 */
export function parseMany(sample: string): Parsed[] {
  const files: { path: string; lines: string[] }[] = []
  for (const line of sample.split('\n')) {
    const header = HEADER.exec(line)
    if (header?.[1]) files.push({ path: header[1], lines: [] })
    else if (files.length === 0) files.push({ path: 'sample.tsx', lines: [line] })
    else files[files.length - 1]?.lines.push(line)
  }
  return files.map((file) => parse({ path: file.path, text: file.lines.join('\n') }))
}

/** The first file of a sample: the one a rule that looks at one file is given. */
export function parseOne(sample: string): Parsed {
  const [first] = parseMany(sample)
  if (first === undefined) throw new Error('A sample must hold at least one line.')
  return first
}
