/**
 * What each chapter builds, as the keys of the pipeline's steps. `guard` is the band under the agent's steps and `scoring` comes after the run.
 * Chapter 1 says what the system read (checks and evidence); chapter 2 loads the morning on each market's clock and sets the recheck; chapter 3 is the
 * checks and their states, with the limit; chapter 1 ends by starting the full run, and chapter 4 reads what the helpers investigate and the lead agent joins; chapter 5 is the guard; chapter 6
 * checks every number, drafts, lets the judge mark them and has a person approve; chapter 7 scores the run and rechecks at 14:15; chapter 8 starts the run on its schedule.
 * No chapter builds the hold or trade decision or the remembering (steps 14 and 16): a person does them on the board and in the files, and the strip leaves them quiet.
 */
export const BUILT_IN: Record<number, readonly string[]> = {
  1: ['checks', 'findings', 'trigger'],
  2: ['load', 'context', 'recheck'],
  3: ['checks', 'classify'],
  4: ['chief', 'investigate', 'correlate'],
  5: ['guard'],
  6: ['cite', 'drafts', 'judge', 'approval'],
  7: ['scoring', 'recheck'],
  8: ['trigger'],
}

export const isBuiltIn = (chapter: number, key: string): boolean => BUILT_IN[chapter]?.includes(key) ?? false
