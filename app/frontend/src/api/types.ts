import type { components } from './schema'

/**
 * A type of the server's answers, by the name the backend gives it in its OpenAPI document: `Schema<'Pipeline'>`. The generated file
 * (`schema.d.ts`) is never edited; each feature names the types it uses from here.
 */
export type Schema<Name extends keyof components['schemas']> = components['schemas'][Name]
