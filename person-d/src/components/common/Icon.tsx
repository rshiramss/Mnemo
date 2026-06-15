// One consistent icon language: 1.6px stroke, 16px grid, rounded joins.
// Replaces the assorted unicode glyphs scattered through the old UI.

type IconName =
  | 'feed'
  | 'shield'
  | 'recall'
  | 'plug'
  | 'check'
  | 'alert'
  | 'arrow-right'
  | 'reset'
  | 'play'

interface IconProps {
  name: IconName
  size?: number
  className?: string
}

const PATHS: Record<IconName, JSX.Element> = {
  feed: (
    <>
      <path d="M3 5.5h14M3 10h14M3 14.5h9" />
      <circle cx="15.5" cy="14.5" r="1.4" />
    </>
  ),
  shield: (
    <>
      <path d="M10 2.5 4 5v4.2c0 3.5 2.4 6.2 6 8.3 3.6-2.1 6-4.8 6-8.3V5l-6-2.5Z" />
      <path d="m7.6 9.7 1.8 1.8 3.2-3.4" />
    </>
  ),
  recall: (
    <>
      <path d="M4 9a6 6 0 1 1 .9 3.2" />
      <path d="M4 5.5V9h3.5" />
    </>
  ),
  plug: (
    <>
      <path d="M7 2.5v3.5M13 2.5v3.5" />
      <path d="M5 6h10v2.5a5 5 0 0 1-10 0V6Z" />
      <path d="M10 13.5V17.5" />
    </>
  ),
  check: <path d="m4 10.5 3.5 3.5L16 5.5" />,
  alert: (
    <>
      <path d="M10 6v5" />
      <circle cx="10" cy="14" r="0.6" fill="currentColor" stroke="none" />
    </>
  ),
  'arrow-right': <path d="M4 10h12M11 5l5 5-5 5" />,
  reset: (
    <>
      <path d="M4.5 10a5.5 5.5 0 1 0 1.7-4" />
      <path d="M4 4v3.5h3.5" />
    </>
  ),
  play: <path d="M6.5 4.5 14.5 10l-8 5.5V4.5Z" fill="currentColor" stroke="none" />,
}

export function Icon({ name, size = 16, className = '' }: IconProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.6}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      {PATHS[name]}
    </svg>
  )
}
