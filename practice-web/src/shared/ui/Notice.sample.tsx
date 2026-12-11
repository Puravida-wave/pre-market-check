import { Notice } from './ui'

/** Copy this: a line that tells how things stand. Danger is read out at once; the others wait to be read. */
export function NoticeSample() {
  return (
    <>
      <Notice tone="ok">The checks ran at 07:45 UTC.</Notice>
      <Notice tone="warn">One wall is down: the guard is not on.</Notice>
      <Notice tone="danger">The server refused to answer.</Notice>
    </>
  )
}
