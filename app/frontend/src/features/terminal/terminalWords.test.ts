import { describe, expect, it } from 'vitest'
import { aTerminal } from './test/answers'
import { claudeWords, endedWords, notesOf, ranWords, refusalWords, unreadWords } from './terminalWords'

describe('how a line typed earlier ended, as the desk log has it', () => {
  it.each<[number | null, number | null, string]>([
    [0, 2, 'exit 0 · 2 s'],
    [1, 0, 'exit 1 · 0 s'],
    [2, null, 'exit 2 · how long not recorded'],
    [null, 3, 'exit not recorded · 3 s'],
    [null, null, 'exit not recorded · how long not recorded'],
  ])('says exit %s after %s seconds as %s: a recorded zero is shown, and a part nobody recorded is said so', (exit, seconds, words) => {
    expect(ranWords(exit, seconds)).toBe(words)
  })
})

describe('what the guard said of a line it refused, as the desk log has it', () => {
  const [, refused] = aTerminal().history ?? []
  if (refused === undefined) throw new Error('The sample terminal has a refused line.')

  it('says the guard\'s own sentence, and that none is recorded when the log has none', () => {
    expect(refusalWords(refused)).toBe('Approving is for a named person in the app.')
    expect(refusalWords({ ...refused, sentence: null })).toBe("The guard's sentence is not recorded.")
  })
})

describe('how a line run in the panel ended, as the server answered it', () => {
  it.each<[number | null, number, string]>([
    [0, 2, 'exit 0 · 2 s'],
    [3, 0, 'exit 3 · 0 s'],
    [null, 600, 'no exit code: it outlived the kill · 600 s'],
  ])('says exit %s after %s seconds as %s: no exit code means the line outlived the kill, which is not a zero', (exit, seconds, words) => {
    expect(endedWords({ exit, seconds })).toBe(words)
  })
})

describe('what the Terminal says of a part the server could not read', () => {
  it('names the part, then says the server\'s own sentence for it, one line for each sentence', () => {
    const problems = [
      { part: 'history', sentence: 'The desk log could not be read.' },
      { part: 'history', sentence: 'It is full.' },
      { part: 'claude', sentence: 'No job card.' },
    ]
    expect(unreadWords('The lines typed earlier', 'history', problems)).toEqual([
      'The lines typed earlier could not be read: The desk log could not be read.',
      'The lines typed earlier could not be read: It is full.',
    ])
  })

  it('says that the server gave no sentence when it gave none, and never leaves the part unsaid', () => {
    expect(unreadWords('The lines typed earlier', 'history', [])).toEqual([
      'The lines typed earlier could not be read: This part could not be read, and the server did not say why.',
    ])
  })

  it('says the runner\'s sentence when a question to Claude cannot be asked, that it gave none when it gave none, and nothing when it can be', () => {
    const base = { available: true, sentence: null, model: 'claude-opus-5-5', max_budget_usd: '$10.00' }
    expect(claudeWords(base)).toEqual([])
    expect(claudeWords({ ...base, available: false, sentence: 'Claude Code is not signed in.' })).toEqual(['Claude Code is not signed in.'])
    expect(claudeWords({ ...base, available: false })).toEqual(['A question to Claude cannot be asked now, and the server did not say why.'])
  })
})

describe('what stands above the Terminal\'s lines', () => {
  it('is nothing when every part was read and a question can be asked', () => {
    expect(notesOf(aTerminal())).toEqual([])
  })

  it('says the server\'s sentence for a log read in part, and still has the lines it could read', () => {
    const state = aTerminal({ problems: [{ part: 'history', sentence: '2 lines of the desk log could not be read and are left out.' }] })
    expect(notesOf(state)).toEqual(['2 lines of the desk log could not be read and are left out.'])
    expect(state.history).toHaveLength(2)
  })

  it('says each part that is null, the log first, and keeps what is said of one apart from the other', () => {
    const problems = [{ part: 'claude', sentence: 'The job card could not be read.' }, { part: 'history', sentence: 'The desk log could not be read.' }]
    expect(notesOf(aTerminal({ history: null, claude: null, problems }))).toEqual([
      'The lines typed earlier could not be read: The desk log could not be read.',
      'Whether a question to Claude can be asked could not be read: The job card could not be read.',
    ])
  })
})
