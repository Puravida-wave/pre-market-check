import { createRealApi, type Api } from './client'

/** The one client the screens share. */
export const api: Api = createRealApi()

export type { Api } from './client'
