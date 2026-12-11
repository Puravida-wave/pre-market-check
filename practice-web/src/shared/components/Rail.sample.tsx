import { Rail } from './Rail'

/** Copy this: the numbered list down the left, under its headings. The entry the page shows is the current one; the one to look at next is marked. */
export function RailSample() {
  const groups = [
    {
      label: 'Code calculates',
      entries: [
        { key: 'trigger', n: 1, name: 'Start the run', href: '#/step/1', current: false, more: <span>Done</span> },
        { key: 'context', n: 2, name: 'Find the open markets', href: '#/step/2', current: true, marked: true, more: <span>Working</span> },
      ],
    },
  ]
  return <Rail label="The run" listLabel="The steps" groups={groups} foot={<span>Light theme</span>} />
}
