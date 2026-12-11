import type { DeskPerson, DeskRole, Ready, ReadyCheck } from '../../shared/api/types'
import { APPROVE_DRAFTS, DECIDE_HOLD_OR_TRADE } from '../../shared/lib/permissions'
import { capital } from '../../shared/lib/format'
import { chapterStart, formatRoute } from '../lib/route'
import { ATTENTION, GOOD, QUIET } from './shared'
import type { Happened, ItemCard } from './types'

/** Whether the machine is ready: no line asks for a fix, and the summary does not say NOT READY. */
export const isReady = (ready: Ready | null): boolean => ready !== null && ready.checks.length > 0 && ready.checks.every((c) => c.level !== 'fix') && !/^NOT READY/i.test(ready.summary)

const CHIP = { ok: GOOD('OK'), fix: ATTENTION('FIX'), note: QUIET('Note') }

/** "python3_version" as the words it stands for: "Python3 version". */
const titleOf = (key: string): string => {
  const words = key.replace(/[_.-]+/g, ' ').trim()
  return capital(words)
}

const cardOf = (c: ReadyCheck): ItemCard => ({ key: c.key, chip: CHIP[c.level], title: titleOf(c.key), text: c.text })

/** After Check: each line the check of this machine gave, with a tick or a FIX and what to do. */
export function checkedResult(ready: Ready | null): Happened {
  if (!ready) return { todo: 'Press Check first.' }
  const fixes = ready.checks.filter((c) => c.level === 'fix').length
  return {
    chip: isReady(ready) ? GOOD('Ready') : ATTENTION('Needs a fix'),
    headline: isReady(ready) ? 'This machine is ready' : `${fixes === 1 ? 'One thing needs' : `${fixes} things need`} fixing before you start`,
    detail: isReady(ready) ? undefined : 'Do what each FIX line says, then press Check again.',
    cards: ready.checks.map(cardOf),
    notes: [],
  }
}

/** After Tell the facilitator: when everything is in order, the way into chapter 1. Otherwise what is left. */
export function sentResult(ready: Ready | null): Happened {
  if (!ready) return { todo: 'Press Check in the third task first.' }
  if (!isReady(ready)) return { chip: ATTENTION('Needs a fix'), headline: 'Not ready yet', detail: 'Fix the lines marked FIX in the third task, press Check again, then copy the line.', cards: [], notes: [] }
  return {
    chip: GOOD('Ready'),
    headline: 'Ready. Go to chapter 1.',
    cards: [{ key: 'go', chip: GOOD('Ready'), title: 'Everything is in order', text: 'Ready.', link: { text: 'Go to chapter 1.', href: formatRoute(chapterStart(1)) } }],
    notes: [],
  }
}

/** What a person at the desk has said about themselves, and the roles of the desk. `me` is null until they have. */
export interface DeskFacts {
  me: DeskPerson | null
  roles: Record<string, DeskRole>
}

const MAY_WORDS: Record<string, string> = { [APPROVE_DRAFTS]: 'approve or reject drafts', [DECIDE_HOLD_OR_TRADE]: 'decide hold or trade for a market' }

/** After You and your desk: who the person is, what their role may decide, and whether the tasks for people who code are on. */
export function deskResult(desk: DeskFacts | null): Happened {
  if (!desk?.me) return { todo: 'Say who you are first. Your name goes on every limit, decision and answer.' }
  const { me, roles } = desk
  const role = roles[me.role]
  const may = (role?.may ?? []).map((m) => MAY_WORDS[m] ?? m)
  return {
    chip: GOOD('Saved'),
    headline: `You are ${me.name}, ${role?.label ?? me.role}`,
    cards: [
      { key: 'may', chip: may.length ? GOOD('Decides') : QUIET('Reads'), title: 'What your role may decide', text: may.length ? `You may ${may.join(' and ')}. Everyone else is refused, in plain words.` : 'You build and read. Deciding a draft or a market belongs to the desk.' },
      { key: 'codes', chip: me.codes ? GOOD('On') : QUIET('Off'), title: 'The tasks marked If you code', text: me.codes ? 'They are for you.' : 'You can skip them: each says so.' },
    ],
    notes: [{ label: 'NOTE', text: 'The job card and the owners table are seeded from this. Your name goes on every limit, decision and answer you write.' }],
  }
}
