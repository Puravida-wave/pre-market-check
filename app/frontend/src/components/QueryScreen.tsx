import { ErrorState } from '@shared/ui/ui'
import type { UseQueryResult } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { ReadStatus } from './ReadStatus'
import { ScreenHead } from './ScreenHead'
import { ScreenLoading } from './ScreenLoading'

interface QueryScreenProps<Data> {
  query: UseQueryResult<Data>
  /** What is read, in words: "The board". */
  what: string
  /** The screen's title. */
  title: string
  /** The one sentence that comes first. It is made from what was read. */
  answer: (data: Data) => string
  /** What stands beside the title and its sentence, made from what was read. */
  aside?: (data: Data) => ReactNode
  children: (data: Data) => ReactNode
}

/**
 * What a screen shows for what it reads from the server. Five states, each in words: being read for the first time; read, with when; being read
 * again, with the last data kept and marked; failed, with the server's own sentence and a way to try again; and old, because the page lost the
 * server (the bar says so and marks the page). The title is always there, and the sentence that answers the screen's question comes first once there
 * is something to answer with.
 */
export function QueryScreen<Data>({ query, what, title, answer, aside, children }: QueryScreenProps<Data>) {
  if (query.data === undefined) {
    return (
      <>
        <h1 className="dx-wait-title">{title}</h1>
        {query.isError
          ? <ErrorState title={`${what} did not load`} message={query.error.message} onRetry={() => void query.refetch()} />
          : <ScreenLoading what={what} />}
      </>
    )
  }
  return (
    <>
      <ScreenHead title={title} answer={answer(query.data)} aside={aside?.(query.data)} />
      <ReadStatus query={query} what={what} />
      {children(query.data)}
    </>
  )
}
