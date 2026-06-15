import type { ConnectionState } from '../hooks/useConnection'
import { StatusDot } from './common/StatusDot'
import { Icon } from './common/Icon'
import { useDemo } from '../demo/useDemo'

interface HeaderProps {
  repo: string
  repos: string[]
  onRepoChange: (r: string) => void
  connection: ConnectionState
}

export function Header({ repo, repos, onRepoChange, connection }: HeaderProps) {
  const live = connection.mode === 'live'
  const demo = useDemo()

  return (
    <header className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3 border-b border-line px-5 py-3.5 sm:px-7">
      {/* Brand */}
      <div className="flex items-center gap-3">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-accent/30 bg-accent/10 shadow-glow">
          <span className="font-mono text-base font-semibold leading-none text-accent">M</span>
        </div>
        <div className="leading-none">
          <h1 className="text-[15px] font-semibold tracking-tight text-text">Mnemo</h1>
          <p className="label mt-1">local memory plane</p>
        </div>
      </div>

      {/* Controls */}
      <div className="ml-auto flex items-center gap-2.5">
        <label className="flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-1.5">
          <span className="label">repo</span>
          <select
            value={repo}
            onChange={(e) => onRepoChange(e.target.value)}
            disabled={demo.active}
            className="cursor-pointer bg-transparent font-mono text-[12px] text-text outline-none disabled:cursor-not-allowed disabled:opacity-60"
          >
            {repos.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>
        </label>

        <div
          className="flex items-center gap-2 rounded-lg border px-3 py-1.5"
          style={{
            borderColor: live ? 'rgba(118,185,0,0.3)' : 'rgba(239,138,106,0.25)',
            backgroundColor: live ? 'rgba(118,185,0,0.07)' : 'transparent',
          }}
          title={
            live
              ? `Connected to memory-core at ${connection.memoryUrl}`
              : 'memory-core unreachable — serving bundled seed data'
          }
        >
          <StatusDot color={live ? '#76b900' : '#ef8a6a'} live={live} />
          <span className="text-[12px] font-medium" style={{ color: live ? '#93d717' : '#ef8a6a' }}>
            {live ? 'connected' : 'seed mode'}
          </span>
        </div>

        {!demo.active && (
          <button
            onClick={demo.start}
            className="flex items-center gap-1.5 rounded-lg border border-accent/40 bg-accent/10 px-3 py-1.5 text-[12px] font-semibold text-accent transition-colors hover:bg-accent/20"
          >
            <Icon name="play" size={13} />
            run demo
          </button>
        )}
      </div>
    </header>
  )
}
