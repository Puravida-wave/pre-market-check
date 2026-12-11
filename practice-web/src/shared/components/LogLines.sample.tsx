import { LogLines } from './LogLines'

/** Copy this: the lines of a log with their time and who, newest first; a stopped line says so in a word. */
export function LogLinesSample() {
  const lines = [
    { key: '2', time: '07:46:10', who: 'agent', text: 'ran approve', flag: 'stopped' },
    { key: '1', time: '07:45:02', who: 'code', text: 'ran the checks', flag: null },
  ]
  return <LogLines label="The last 2 lines, 1 stopped" lines={lines} />
}
