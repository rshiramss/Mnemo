import { useDemo } from '../../demo/useDemo'
import { Icon } from '../common/Icon'

/** Presenter control bar — replaces the footer while the demo runs. */
export function DemoBar() {
  const { stepIndex, totalSteps, isFirst, isLast, next, prev, restart, exit } = useDemo()

  return (
    <div className="flex items-center justify-between gap-4 border-t border-line bg-surface px-4 py-2.5 sm:px-6">
      {/* Left — exit + label */}
      <div className="flex items-center gap-2.5">
        <button
          onClick={exit}
          className="rounded-md border border-line px-2.5 py-1 text-[12px] text-muted transition-colors hover:border-line-2 hover:text-text"
        >
          exit demo
        </button>
        <span className="label hidden sm:inline">capture walkthrough</span>
      </div>

      {/* Center — progress */}
      <div className="flex items-center gap-3">
        <div className="hidden items-center gap-1.5 sm:flex">
          {Array.from({ length: totalSteps }).map((_, i) => (
            <span
              key={i}
              className="h-1.5 rounded-full transition-all duration-300"
              style={{
                width: i === stepIndex ? 18 : 6,
                backgroundColor: i <= stepIndex ? '#76b900' : '#272e28',
              }}
            />
          ))}
        </div>
        <span className="num text-[12px] text-muted">
          {stepIndex + 1} <span className="text-faint">/ {totalSteps}</span>
        </span>
      </div>

      {/* Right — transport */}
      <div className="flex items-center gap-2">
        <span className="mr-1 hidden font-mono text-[10.5px] text-faint lg:inline">
          Space / → next · ← back · R · Esc
        </span>
        <button
          onClick={restart}
          title="restart (R)"
          className="rounded-md border border-line p-1.5 text-muted transition-colors hover:border-line-2 hover:text-text"
        >
          <Icon name="reset" size={15} />
        </button>
        <button
          onClick={prev}
          disabled={isFirst}
          title="back (←)"
          className="rounded-md border border-line p-1.5 text-muted transition-colors hover:border-line-2 hover:text-text disabled:cursor-not-allowed disabled:opacity-35"
        >
          <Icon name="arrow-right" size={15} className="rotate-180" />
        </button>
        <button
          onClick={next}
          disabled={isLast}
          title="next (Space / →)"
          className="flex items-center gap-1.5 rounded-md bg-accent px-3 py-1.5 text-[12px] font-semibold text-bg transition-colors hover:bg-accent-2 disabled:cursor-not-allowed disabled:opacity-40"
        >
          next
          <Icon name="arrow-right" size={15} />
        </button>
      </div>
    </div>
  )
}
