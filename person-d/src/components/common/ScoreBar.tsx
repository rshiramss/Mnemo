interface ScoreBarProps {
  /** Value in [0,1]. */
  value: number
  /** Optional gate threshold to mark on the track. */
  gate?: number
  color?: string
}

/** Slim score meter with an optional gate marker (e.g. SIM_GATE=0.80). */
export function ScoreBar({ value, gate, color = '#76b900' }: ScoreBarProps) {
  const pct = Math.max(0, Math.min(1, value)) * 100
  const passed = gate === undefined ? true : value >= gate
  const barColor = gate === undefined ? color : passed ? color : '#ef8a6a'

  return (
    <div className="relative h-1.5 w-full overflow-hidden rounded-full bg-surface-3">
      <div
        className="h-full rounded-full transition-[width] duration-700 ease-out"
        style={{ width: `${pct}%`, backgroundColor: barColor }}
      />
      {gate !== undefined && (
        <div
          className="absolute inset-y-[-2px] w-px bg-text/50"
          style={{ left: `${Math.min(100, gate * 100)}%` }}
        />
      )}
    </div>
  )
}
