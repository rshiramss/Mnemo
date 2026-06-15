interface RecallBlockProps {
  block: string
}

/**
 * The injected memory block exactly as the proxy prepends it to the model's
 * request — what the model silently receives this turn.
 */
export function RecallBlock({ block }: RecallBlockProps) {
  return (
    <div className="overflow-hidden rounded-lg bg-surface-2/70" style={{ boxShadow: 'inset 2px 0 0 #76b900' }}>
      <div className="flex items-center justify-between px-3 py-2">
        <span className="label normal-case tracking-normal text-accent/80">injected system context</span>
        <span className="label">augment-only</span>
      </div>
      <pre className="scroll-slim max-h-[260px] overflow-auto whitespace-pre-wrap break-words border-t border-line/70 px-3 py-3 font-mono text-[12px] leading-relaxed text-muted">
        {block}
      </pre>
    </div>
  )
}
