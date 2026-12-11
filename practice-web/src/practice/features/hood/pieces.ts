import type { Facts } from '../../happened/types'
import { settingNamed } from '../../happened/chapter2'
import { BORROW_LIMIT_SETTING } from '../../chapters/content'
import { londonFinding } from '../../happened/chapter6'

/**
 * A real piece of the system a chapter is about, to read and not to change. It is a file the server hands out read only (`path`, with the lines to mark),
 * or lines the app makes from what it already holds (`lines`). The caption says in plain words what to look at.
 */
export interface Piece {
  id: string
  title: string
  caption: string
  path?: string
  mark?: RegExp
  lines?: string[]
}

const HELPER_FILES = ['systems-connectivity', 'prices-positions', 'risk-changes', 'forecasts-alphas']

const file = (path: string, title: string, caption: string, mark: RegExp): Piece => ({ id: path, title, caption, path, mark })

/** The number check, one line for each quote the findings cite: found at its source, or not. */
function quoteLines(facts: Facts): string[] {
  const check = facts.run?.citation_check
  if (!check) return []
  const failed = check.failures.map((f) => f.message)
  const citations = (facts.run?.findings?.findings ?? []).flatMap((f) => f.citations ?? [])
  const counts = check.counts
  const head = [`${counts.citations_resolved} of ${counts.citations_checked} quotes found in their files`]
  return [...head, ...citations.slice(0, 8).map((c) => `${failed.some((m) => m.includes(c.file)) ? 'not found' : 'found'}  ${c.file}:${c.line}  ${c.value ?? c.quote ?? c.field ?? ''}`.trimEnd())]
}

/** The answer key against the findings: what a person wrote, and whether the run has a finding for it. */
function answerLines(facts: Facts): string[] {
  const key = facts.answerKey?.expected_findings ?? []
  const findings = facts.run?.findings?.findings ?? []
  return key.map((k) => {
    const found = findings.some((f) => f.item_ids?.some((id) => k.item_ids_any.includes(id)))
    return `${found ? 'found' : 'missed'}  ${k.name}: ${String(k.state).replace(/_/g, ' ')}${k.owner_contains ? `, ${k.owner_contains}` : ''}`
  })
}

/** The path check's lines: what the agent did, and whether each passed. */
function pathLines(facts: Facts): string[] {
  return (facts.run?.path?.checks ?? []).map((c) => `${c.passed === null ? 'note' : c.passed ? 'passed' : 'failed'}  ${c.label}`)
}

/** The pieces of the system chapter `chapter` is about, in the order a person reads them. */
export function piecesFor(chapter: number, facts: Facts): Piece[] {
  switch (chapter) {
    case 1:
      return [file('premarket/checks/check_05_alerts.py', 'The alert check', 'The levels this check treats as blocking. A level it does not list never blocks, which is how a Critical alert passed.', /error|critical|level|blocking/i)]
    case 2: {
      const info = facts.run?.run
      return [
        file('premarket/core/csvio.py', 'The loader', 'An empty cell is kept as missing. It is never turned into zero.', /missing|empty|blank|none|""/i),
        { id: 'run.json', title: 'run.json', caption: 'The clock every market was judged at, and the phase of the run.', lines: info ? [`"at": "${info.at ?? ''}"`, `"phase": "${info.phase}"`, `"started_at": "${info.started_at}"`] : [] },
      ]
    }
    case 3: {
      const limit = settingNamed(facts.settings, BORROW_LIMIT_SETTING)
      return [
        file('premarket/checks/check_03_borrow.py', 'The borrow check', 'Code compares the share approved with the limit. The AI is not asked.', /ratio|limit|threshold|approved/i),
        file('config/thresholds.json', 'The desk\'s settings', limit ? `The limit the desk set, ${limit.value}, by ${limit.set_by}. It is the line marked.` : 'The limit is the line marked: it is empty until the desk sets it.', /borrow|min_approval_ratio/),
      ]
    }
    case 4:
      return [
        ...HELPER_FILES.map((name) => file(`.claude/agents/${name}.md`, name, 'The tools line is the line marked: what this helper may use.', /^tools:/)),
        file('.claude/skills/premarket-run/SKILL.md', 'The skill', 'The step that hands each area of the morning to its helper.', /helper|delegate|hand|agent/i),
      ]
    case 5:
      return [
        file('.claude/hooks/guard.py', 'The guard', 'The rules that stop an action before it runs.', /deny|block|refus|approv|acknowledg/i),
        file('.claude/settings.json', 'The deny rules', 'What Claude Code may not do at all, whatever it is asked.', /deny|Bash\(|Edit\(|Write\(/),
      ]
    case 6: {
      const route = londonFinding(facts.run)?.route
      return [
        file('config/routing.json', 'The owners table', route ? `The row for ${route.replace(/_/g, ' ')} is the one used: the owner comes from this table, not from the agent.` : 'The owner comes from this table, not from the agent.', route ? new RegExp(route) : /owner/),
        { id: 'quotes', title: 'The number check', caption: 'Each quote a finding makes, and whether code found it in the file.', lines: quoteLines(facts) },
      ]
    }
    case 7:
      return [
        { id: 'answers', title: 'Your answer key against the findings', caption: 'Each line you wrote, and whether the run has a finding for it.', lines: answerLines(facts) },
        { id: 'path', title: 'The path check', caption: 'What the agents did, line by line, and whether each line passed.', lines: pathLines(facts) },
      ]
    case 8:
      return [
        file('config/schedule.json', 'The schedule', 'When the system runs by itself, one time for each market.', /"at"|"name"|steps/),
        file('agent.json', 'The job card', 'Who owns the job, who covers, and when the result must be ready.', /owner|deputy|ready_by/),
      ]
    default:
      return []
  }
}
