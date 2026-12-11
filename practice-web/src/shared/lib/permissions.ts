/** What a role may decide, as the server words it in `roles.<id>.may` (`GET /api/desk`, `GET /api/meta`). The one place the two words are written. */
export const APPROVE_DRAFTS = 'approve_drafts'
export const DECIDE_HOLD_OR_TRADE = 'decide_hold_or_trade'

/** Whether a role may do something, by the roles the desk lists. A role the desk does not list may do nothing. */
export const roleMay = (roles: Record<string, { may: string[] }>, role: string, permission: string): boolean => roles[role]?.may.includes(permission) ?? false

/** The labels of the roles that may do something, as the desk lists them: "Execution trader" for deciding hold or trade. */
export const labelsOfRolesThatMay = (roles: Record<string, { label: string; may: string[] }>, permission: string): string[] => Object.values(roles).filter((r) => r.may.includes(permission)).map((r) => r.label)
