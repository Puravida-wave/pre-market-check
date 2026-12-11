// What PUT /desk answers (and GET /desk): the people the desk has saved and the roles it lists, key for key as the server sends it.
import { ROLES, ANA, BEN, TOM } from '../../../test/meta'
import type { Schema } from '../../../api/types'

/** PUT /desk, and GET /desk: the people the desk has saved and the roles it lists, after a person said who they are. */
type DeskAnswer = Schema<'Desk'>

/** The desk after a person said who they are: the same people and roles the desk lists, plus the person given. */
export const aDeskAnswer = (desk: Partial<DeskAnswer> = {}): DeskAnswer => ({ people: [ANA, TOM, BEN], roles: ROLES, problems: [], ...desk })
