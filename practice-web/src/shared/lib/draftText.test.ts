import { describe, expect, it } from 'vitest'
import { parseDraft, piecesOf } from './draftText'

describe('a draft read as markdown, for reading only', () => {
  it('reads bold words and file names inside a line, and leaves the rest as written', () => {
    expect(piecesOf('**To:** Broker (`borrow_check.csv:4`) and 0.5 * 2')).toEqual([
      { kind: 'bold', text: 'To:' }, { kind: 'text', text: ' Broker (' }, { kind: 'code', text: 'borrow_check.csv:4' }, { kind: 'text', text: ') and 0.5 * 2' },
    ])
    expect(piecesOf('')).toEqual([])
    expect(piecesOf('****')).toEqual([{ kind: 'text', text: '****' }])
  })

  it('reads headings by their level, paragraphs that keep their lines, and lists of either kind', () => {
    const blocks = parseDraft('# Title\n\n**To:** ATI\n**Subject:** down\n\n## What we found\n\n- one\n- two\n  carried on\n\n1. first\n2) second\n')
    expect(blocks.map((b) => b.kind)).toEqual(['heading', 'paragraph', 'heading', 'list', 'list'])
    expect(blocks[0]).toMatchObject({ kind: 'heading', level: 1 })
    expect(blocks[1]).toMatchObject({ kind: 'paragraph', lines: [[{ kind: 'bold', text: 'To:' }, { kind: 'text', text: ' ATI' }], [{ kind: 'bold', text: 'Subject:' }, { kind: 'text', text: ' down' }]] })
    expect(blocks[3]).toMatchObject({ kind: 'list', ordered: false })
    expect((blocks[3] as { items: unknown[][] }).items).toHaveLength(2)
    expect((blocks[3] as { items: { text: string }[][] }).items[1]!.map((p) => p.text).join('')).toBe('two carried on')
    expect(blocks[4]).toMatchObject({ kind: 'list', ordered: true })
    expect((blocks[4] as { items: unknown[][] }).items).toHaveLength(2)
  })

  it('starts a new block where the kind changes, and reads an empty text as nothing', () => {
    expect(parseDraft('Words\n- a\n1. b\nMore').map((b) => b.kind)).toEqual(['paragraph', 'list', 'list', 'paragraph'])
    expect(parseDraft('')).toEqual([])
    expect(parseDraft('\r\n\r\n')).toEqual([])
  })
})
