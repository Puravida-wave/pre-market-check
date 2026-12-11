import { expect, it } from 'vitest'
import type { Rule } from './offence'

/** One rule with two small samples of source: one that keeps it, one that breaks it at this line. */
export interface Proof<Input> {
  rule: Rule<Input>
  kept: string
  broken: string
  line: number
}

/** The proofs of one rule, written short: `const sum = proofOf(NO_SUM)` and then `sum(kept, broken, line)`. The line is the first by default. */
export function proofOf<Input>(rule: Rule<Input>): (kept: string, broken: string, line?: number) => Proof<Input> {
  return (kept, broken, line = 1) => ({ rule, kept, broken, line })
}

/** A rule nobody has seen fail is not a gate. Each proof says: the kept sample has no offender, and the broken one has one, at its line. */
export function proveBothWays<Input>(proofs: Proof<Input>[], read: (sample: string) => Input): void {
  for (const { rule, kept, broken, line } of proofs) {
    it(`proof: "${rule.sentence}" holds on a sample that keeps it`, () => {
      expect(rule.find(read(kept))).toEqual([])
    })
    it(`proof: "${rule.sentence}" fails on a sample that breaks it, at line ${line}`, () => {
      const offenders = rule.find(read(broken))
      expect(offenders.length).toBeGreaterThan(0)
      expect(offenders[0]?.line).toBe(line)
    })
  }
}

/** The failure of a rule over the real source: every offender, one to a line, or nothing. */
export function expectNone(lines: string[]): void {
  if (lines.length > 0) expect.fail(`${lines.length} offender${lines.length === 1 ? '' : 's'}:\n${lines.join('\n')}`)
}

/** A rule that reads no file holds for nothing: the reader must have found something. */
export function expectFound(what: string, count: number): void {
  if (count === 0) expect.fail(`No ${what} found: a rule over no file holds for nothing.`)
}

/** What a test that reads and parses the whole source may take, in milliseconds: a slow or busy machine needs more than the default five seconds. */
export const READS_THE_SOURCE = 30_000
