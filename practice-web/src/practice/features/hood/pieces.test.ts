import { describe, expect, it } from 'vitest'
import { borrowLimit, practiceFacts, practiceRun } from '../../test/practiceFixtures'
import { answerKeyOf, passingCitations } from '../../test/runState'
import { piecesFor } from './pieces'

const london = { finding_id: 'F-12', title: 'XLON feed', state: 'discrepancy' as const, route: 'feed_connectivity', item_ids: ['5:XLON_MD_Primary'], citations: [{ file: 'alerts_check.csv', line: 2, value: 'Critical' }, { file: 'feed_health_check.csv', line: 2, value: '1.00' }] }
const files = (chapter: number, patch = {}) => piecesFor(chapter, practiceFacts(patch)).map((p) => p.path ?? p.id)

describe('the piece of the system each chapter is about', () => {
  it('reads the alert check in chapter 1 and the loader with run.json in chapter 2', () => {
    expect(files(1)).toEqual(['premarket/checks/check_05_alerts.py'])
    expect(files(2)).toEqual(['premarket/core/csvio.py', 'run.json'])
  })

  it('reads the borrow check and the desk\'s settings in chapter 3, and says who set the limit', () => {
    expect(files(3)).toEqual(['premarket/checks/check_03_borrow.py', 'config/thresholds.json'])
    expect(piecesFor(3, practiceFacts())[1]!.caption).toContain('empty until the desk sets it')
    expect(piecesFor(3, practiceFacts({ settings: [borrowLimit(0.85)] }))[1]!.caption).toBe('The limit the desk set, 0.85, by Ana Ruiz. It is the line marked.')
  })

  it('reads the four helpers with their tools line, and the skill, in chapter 4', () => {
    const pieces = piecesFor(4, practiceFacts())
    expect(pieces.map((p) => p.path)).toEqual(['.claude/agents/systems-connectivity.md', '.claude/agents/prices-positions.md', '.claude/agents/risk-changes.md', '.claude/agents/forecasts-alphas.md', '.claude/skills/premarket-run/SKILL.md'])
    expect(pieces[0]!.mark!.test('tools: Read, Grep, Glob')).toBe(true)
    expect(pieces[0]!.mark!.test('You investigate pre-market items')).toBe(false)
  })

  it('reads the guard and the deny rules in chapter 5', () => {
    expect(files(5)).toEqual(['.claude/hooks/guard.py', '.claude/settings.json'])
  })

  it('reads the owners table row of the finding\'s route, and the number check per quote, in chapter 6', () => {
    const facts = practiceFacts({ run: practiceRun({ findings: { findings: [london] }, citation_check: passingCitations({ ok: false, status: 'fail', counts: { ...passingCitations().counts, citations_checked: 2, citations_resolved: 1 }, failures: [{ rule: 1, where: 'F-12', message: '0.5 is not in feed_health_check.csv line 2, which says 1.00.' }] }) }) })
    const [routing, quotes] = piecesFor(6, facts)
    expect(routing).toMatchObject({ path: 'config/routing.json', caption: 'The row for feed connectivity is the one used: the owner comes from this table, not from the agent.' })
    expect(routing!.mark!.test('"feed_connectivity": { "owner": "Platform Support" }')).toBe(true)
    expect(quotes!.lines).toEqual(['1 of 2 quotes found in their files', 'found  alerts_check.csv:2  Critical', 'not found  feed_health_check.csv:2  1.00'])
    expect(piecesFor(6, practiceFacts())[1]!.lines).toEqual([])
  })

  it('compares the answer key with the findings, and lists the path check, in chapter 7', () => {
    const key = answerKeyOf({ expected_findings: [{ name: 'London market data', item_ids_any: ['5:XLON_MD_Primary'], state: 'discrepancy' as const, owner_contains: 'Platform' }, { name: 'AAPL restriction', item_ids_any: ['6b:RI-000782'], state: 'discrepancy' as const }] })
    const path = { checks: [{ id: 'a', label: 'Read before quoting', passed: true, detail: '', evidence: [] }, { id: 'b', label: 'Number check last', passed: false, detail: '', evidence: [] }, { id: 'c', label: 'Budget', passed: null, detail: '', evidence: [] }] } as never
    const [answers, checks] = piecesFor(7, practiceFacts({ answerKey: key, run: practiceRun({ findings: { findings: [london] }, path }) }))
    expect(answers!.lines).toEqual(['found  London market data: discrepancy, Platform', 'missed  AAPL restriction: discrepancy'])
    expect(checks!.lines).toEqual(['passed  Read before quoting', 'failed  Number check last', 'note  Budget'])
  })

  it('reads the schedule and the job card in chapter 8, and nothing for a chapter that has no piece', () => {
    expect(files(8)).toEqual(['config/schedule.json', 'agent.json'])
    expect(piecesFor(9, practiceFacts())).toEqual([])
  })

  it('gives every piece a title and a caption in plain words, with no dashes', () => {
    for (let chapter = 1; chapter <= 8; chapter += 1) {
      for (const p of piecesFor(chapter, practiceFacts({ run: practiceRun() }))) {
        expect(p.title.length).toBeGreaterThan(2)
        expect(p.caption.length).toBeGreaterThan(20)
        expect(`${p.title} ${p.caption}`).not.toMatch(/[–—]/)
        expect(Boolean(p.path) !== Boolean(p.lines)).toBe(true)   // a file, or lines the app made: one of them
      }
    }
  })
})
