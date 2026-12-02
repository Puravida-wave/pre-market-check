/**
 * The words of the system in plain words, in one place: what a status or a term means, as a person on the desk would say it.
 * Every screen that explains a word takes it from here, so one word has one meaning.
 */
export interface Entry {
  id: string
  /** The word as it is shown. */
  term: string
  /** The forms a sentence may use, as the source of a case-insensitive pattern. */
  forms: string
  /** One or two plain sentences. */
  meaning: string
}

export const GLOSSARY: Entry[] = [
  { id: 'missing-evidence', term: 'Missing evidence', forms: 'missing evidence', meaning: 'The file has no answer for this, so the system cannot say yes or no. A blank is never treated as zero.' },
  { id: 'discrepancy', term: 'Discrepancy', forms: 'discrepanc(?:y|ies)', meaning: 'Two sources disagree, or a figure breaks a rule. A person needs to look at it.' },
  { id: 'known-explanation', term: 'Known explanation', forms: 'known explanations?', meaning: 'A discrepancy that someone has already explained and confirmed, so it is not raised again as something new.' },
  { id: 'not-yet-due', term: 'Not yet due', forms: 'not yet due', meaning: "The time for this check has not come: its market is too far from opening for it to count as a fault yet." },
  { id: 'hook', term: 'Hook', forms: 'hooks?', meaning: 'A small program that Claude Code runs before every action. It can stop the action. The guard is a hook.' },
  { id: 'helper', term: 'Helper', forms: 'helpers?', meaning: "A read-only assistant that Claude's lead agent gives one area of the morning to. It can read and search files, and it cannot change anything." },
  { id: 'number-check', term: 'Number check', forms: 'number checks?', meaning: 'Code opens each file a draft cites and confirms that every number in the draft is really there. It does not ask the AI.' },
  { id: 'answer-key', term: 'Answer key', forms: 'answer keys?', meaning: 'What a correct run must find, written by a person before the run. The score compares the run with it.' },
]

/** The entry a label such as "Missing evidence" or "Discrepancy" is the word for, when it is one. */
export const entryFor = (label: string): Entry | undefined => GLOSSARY.find((e) => new RegExp(`^(?:${e.forms})$`, 'i').test(label.trim()))

type Piece = string | { entry: Entry; text: string }

const ANY = new RegExp(`\\b(?:${GLOSSARY.map((e) => `(${e.forms})`).join('|')})\\b`, 'gi')

/** A text cut into plain pieces and the words that have an entry, so a screen can mark each term. Only the first use of a term in the text is marked. */
export function pieces(text: string): Piece[] {
  const out: Piece[] = []
  const seen = new Set<string>()
  let from = 0
  for (const match of text.matchAll(ANY)) {
    const index = match.findIndex((group, i) => i > 0 && group !== undefined) - 1
    const entry = GLOSSARY[index]
    if (!entry || seen.has(entry.id)) continue
    seen.add(entry.id)
    if (match.index! > from) out.push(text.slice(from, match.index))
    out.push({ entry, text: match[0] })
    from = match.index! + match[0].length
  }
  if (from < text.length) out.push(text.slice(from))
  return out.length ? out : [text]
}

/** The entries whose word a text uses, each once, in the order the text first uses them. */
export const entriesIn = (text: string): Entry[] => pieces(text).flatMap((p) => (typeof p === 'string' ? [] : [p.entry]))
