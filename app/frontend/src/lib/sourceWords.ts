import type { PipelineFile } from '../api/pipeline'

/** The time a source file is as of, as the server wrote it (run.json's clock, "07:45"), or that the server gave none. */
export const asOfWords = (file: Pick<PipelineFile, 'as_of'>): string => (file.as_of === null ? 'no as-of time' : `as of ${file.as_of}`)

/** A file's rows as run.json counts them, or that the run did not count them (step 3 could not read it as a table): never 0, never a blank. */
export const rowsWords = (file: Pick<PipelineFile, 'rows'>): number | string => (file.rows === null ? 'not counted' : file.rows)

/** A file's fingerprint, as run.json records it, or that the run kept none. */
export const fingerprintWords = (file: Pick<PipelineFile, 'fingerprint'>): string => (file.fingerprint === null ? 'no fingerprint' : file.fingerprint)
