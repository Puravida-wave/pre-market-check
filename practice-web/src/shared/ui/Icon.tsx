import type { ReactNode, SVGProps } from 'react'

const PATHS = {
  check: <path d="m5 12.5 4.5 4.5L19 7.5" />,
  'check-circle': (<><circle cx="12" cy="12" r="9" /><path d="m8.5 12.3 2.4 2.4 4.6-4.9" /></>),
  x: <path d="m6.5 6.5 11 11M17.5 6.5l-11 11" />,
  'x-circle': (<><circle cx="12" cy="12" r="9" /><path d="m9 9 6 6M15 9l-6 6" /></>),
  alert: (<><path d="M12 4 21 19H3z" /><path d="M12 10v4.2M12 16.6v.1" /></>),
  info: (<><circle cx="12" cy="12" r="9" /><path d="M12 11v5M12 7.9v.1" /></>),
  clock: (<><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>),
  slash: (<><circle cx="12" cy="12" r="9" /><path d="m6 18 12-12" /></>),
  question: (<><circle cx="12" cy="12" r="9" strokeDasharray="3.2 3" /><path d="M9.6 9.6a2.5 2.5 0 0 1 4.8.9c0 1.6-2.4 2-2.4 3.3M12 16.8v.1" /></>),
  octagon: (<><path d="M8.2 3.5h7.6L20.5 8.2v7.6l-4.7 4.7H8.2L3.5 15.8V8.2z" /><path d="m9.2 9.2 5.6 5.6M14.8 9.2l-5.6 5.6" /></>),
  hourglass: <path d="M7 4h10M7 20h10M8 4c0 4.5 8 5.5 8 8s-8 3.5-8 8M16 4c0 4.5-8 5.5-8 8s8 3.5 8 8" />,
  code: <path d="m9 7-5 5 5 5M15 7l5 5-5 5" />,
  spark: <path d="M12 3.5 13.9 10 20.5 12 13.9 14 12 20.5 10.1 14 3.5 12 10.1 10z" />,
  person: (<><circle cx="12" cy="8.5" r="3.5" /><path d="M5 20c.6-3.6 3.4-5.5 7-5.5s6.4 1.9 7 5.5" /></>),
  folder: <path d="M4 7.5a2 2 0 0 1 2-2h4l2 2.5h6a2 2 0 0 1 2 2v7.5a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z" />,
  file: (<><path d="M7 3.5h7l4 4V20a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4.5a1 1 0 0 1 1-1z" /><path d="M14 3.5V8h4" /></>),
  table: (<><rect x="4" y="5" width="16" height="14" rx="2" /><path d="M4 10h16M4 14.5h16M10 5v14" /></>),
  'panel-left': (<><rect x="4" y="5" width="16" height="14" rx="2" /><path d="M9.5 5v14" /></>),
  'panel-right': (<><rect x="4" y="5" width="16" height="14" rx="2" /><path d="M14.5 5v14" /></>),
  play: <path d="M8 5.5v13l10-6.5z" />,
  stop: <rect x="6.5" y="6.5" width="11" height="11" rx="1.5" />,
  refresh: (<><path d="M19 12a7 7 0 1 1-2.1-5" /><path d="M19.5 4.5v4h-4" /></>),
  search: (<><circle cx="10.5" cy="10.5" r="5.5" /><path d="m15 15 4.5 4.5" /></>),
  'chevron-right': <path d="m9.5 6 6 6-6 6" />,
  'chevron-down': <path d="m6 9.5 6 6 6-6" />,
  external: <path d="M14 4h6v6M20 4l-8.5 8.5M18 14v4.5a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 4 18.5v-11A1.5 1.5 0 0 1 5.5 6H10" />,
  shield: <path d="M12 3.5 19 6v5.5c0 4.3-2.8 7.4-7 9-4.2-1.6-7-4.7-7-9V6z" />,
  'shield-x': (<><path d="M12 3.5 19 6v5.5c0 4.3-2.8 7.4-7 9-4.2-1.6-7-4.7-7-9V6z" /><path d="m9.5 9.5 5 5M14.5 9.5l-5 5" /></>),
  lock: (<><rect x="5" y="11" width="14" height="9" rx="2" /><path d="M8.5 11V8a3.5 3.5 0 0 1 7 0v3" /></>),
  sun: (<><circle cx="12" cy="12" r="4" /><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6 7 7M17 17l1.4 1.4M5.6 18.4 7 17M17 7l1.4-1.4" /></>),
  moon: <path d="M19.5 14.5A8 8 0 0 1 9.5 4.5a8 8 0 1 0 10 10z" />,
  edit: <path d="M5 19v-3.5L15.5 5 19 8.5 8.5 19zM13.5 7 17 10.5" />,
  git: (<><circle cx="6.5" cy="6.5" r="2.2" /><circle cx="6.5" cy="17.5" r="2.2" /><circle cx="17.5" cy="12" r="2.2" /><path d="M8.6 7.5 15.4 11M8.6 16.5l6.8-3.5" /></>),
  flag: <path d="M6 20.5V4.5M6 5h11l-2 3.5 2 3.5H6" />,
  dot: <circle cx="12" cy="12" r="3" />,
  'circle-dashed': <circle cx="12" cy="12" r="8.5" strokeDasharray="2.6 3.1" />,
  'circle-half': (<><circle cx="12" cy="12" r="8.5" /><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor" /></>),
} satisfies Record<string, ReactNode>

export type IconName = keyof typeof PATHS

interface IconProps extends Omit<SVGProps<SVGSVGElement>, 'name'> {
  name: IconName
  size?: number
}

export function Icon({ name, size = 16, ...rest }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      width={size}
      height={size}
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      {...rest}
    >
      {PATHS[name]}
    </svg>
  )
}
