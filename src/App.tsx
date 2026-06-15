import { useEffect } from 'react'
import { Header } from './components/Header'
import { MemoryFeed } from './components/memory-feed/MemoryFeed'
import { GuardPanel } from './components/guard-panel/GuardPanel'
import { RecallInspector } from './components/recall-inspector/RecallInspector'
import { NarrationStrip } from './components/demo/NarrationStrip'
import { DemoBar } from './components/demo/DemoBar'
import { useConnection } from './hooks/useConnection'
import { useRepo } from './hooks/useRepo'
import { DemoProvider, useDemo } from './demo/useDemo'
import { DEMO_REPO } from './demo/script'

export default function App() {
  return (
    <DemoProvider>
      <AppInner />
    </DemoProvider>
  )
}

function AppInner() {
  const { repo, repos, setRepo } = useRepo()
  const connection = useConnection()
  const demo = useDemo()

  // Pin the repo to the demo scenario while the walkthrough runs.
  useEffect(() => {
    if (demo.active) setRepo(DEMO_REPO)
  }, [demo.active, setRepo])

  return (
    <div className="flex h-screen flex-col overflow-hidden">
      <Header repo={repo} repos={repos} onRepoChange={setRepo} connection={connection} />

      {demo.active && <NarrationStrip />}

      <main className="grid min-h-0 flex-1 grid-cols-1 gap-4 overflow-y-auto p-4 lg:grid-cols-[1.12fr_1fr] lg:overflow-hidden lg:p-5">
        {/* Left — the memory building up (spotlit during the demo) */}
        <div className="min-h-0 animate-reveal lg:overflow-hidden">
          <MemoryFeed repo={repo} mode={connection.mode} />
        </div>

        {/* Right — the two active behaviours (dimmed during the capture demo) */}
        <div
          className={`grid min-h-0 gap-4 transition-opacity duration-500 lg:grid-rows-[1.05fr_0.95fr] ${
            demo.active ? 'opacity-40' : 'opacity-100'
          }`}
          aria-hidden={demo.active}
        >
          <div className="min-h-0 animate-reveal [animation-delay:90ms] lg:overflow-hidden">
            <GuardPanel repo={repo} mode={connection.mode} />
          </div>
          <div className="min-h-0 animate-reveal [animation-delay:180ms] lg:overflow-hidden">
            <RecallInspector repo={repo} mode={connection.mode} />
          </div>
        </div>
      </main>

      {demo.active ? (
        <DemoBar />
      ) : (
        <footer className="flex items-center justify-between gap-4 border-t border-line px-5 py-2 font-mono text-[10.5px] text-faint sm:px-7">
          <span className="hidden sm:inline">Capture · Recall · Guard</span>
          <span
            className="flex items-center gap-1.5"
            title={
              connection.online
                ? 'Inference and memory stay on the box — Mnemo never sends data out.'
                : 'Network is down and the dashboard keeps working — zero egress by design.'
            }
          >
            <span
              className="inline-block h-1.5 w-1.5 rounded-full"
              style={{ backgroundColor: connection.online ? '#76b900' : '#ef8a6a' }}
            />
            {connection.online ? 'on-box · zero egress' : 'offline · still running'}
          </span>
          <span>Dell × NVIDIA GB10</span>
        </footer>
      )}
    </div>
  )
}
