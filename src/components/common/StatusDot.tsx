interface StatusDotProps {
  color?: string
  live?: boolean
  size?: number
}

/** A small status dot. When `live`, it gently breathes — used sparingly. */
export function StatusDot({ color = '#76b900', live = false, size = 7 }: StatusDotProps) {
  return (
    <span
      className={`inline-block shrink-0 rounded-full ${live ? 'animate-breathe' : ''}`}
      style={{ width: size, height: size, backgroundColor: color }}
    />
  )
}
