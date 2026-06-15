import { useDemo } from '../../demo/useDemo'

/** Audience-facing caption bar — explains the beat currently on screen. */
export function NarrationStrip() {
  const { caption, tag, stepIndex } = useDemo()
  return (
    <div className="border-b border-accent/20 bg-accent/[0.06] px-5 py-3 sm:px-7">
      {/* key on stepIndex so the caption re-animates each beat */}
      <div key={stepIndex} className="flex animate-rise items-baseline gap-3">
        <span className="flex shrink-0 items-center gap-2">
          <span className="rounded bg-accent/15 px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-[0.16em] text-accent">
            demo
          </span>
          {tag && <span className="label hidden sm:inline">{tag}</span>}
        </span>
        <p className="text-balance text-[14px] leading-relaxed text-text">{caption}</p>
      </div>
    </div>
  )
}
