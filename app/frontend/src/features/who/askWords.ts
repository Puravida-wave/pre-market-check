import { roleWords } from '@shared/lib/format'
import type { Meta, Person } from '../../api/meta'

/** The words of the button that takes a person to the form where they say who they are (the bar's own), and the title of the dialog while it is there. */
export const SAY_WHO = 'Say who you are'

/** What the box of the name says when it holds none: nobody has said, and no role can go on the record. */
export const NOBODY = 'Nobody has said who they are, so no role can go on the record.'

/** What the form says when the desk's people could not be read: it cannot say, and so it does not guess. The server still decides. */
export const UNREAD = "The desk's people could not be read, so this page cannot say whether the name is saved. The server decides."

/** A name the desk saved, with the role it saved for it, in the desk's own words for the role. */
export const savedWords = (person: Person, roles: Meta['roles']): string => `${person.name} is saved at the desk as ${roleWords(person.role, roles)}.`

/** A name the desk did not save: the server's own first sentence for it, said before the server has to refuse. */
export const unsavedWords = (name: string): string => `${name} is not saved at the desk, so no role can go on the record.`
