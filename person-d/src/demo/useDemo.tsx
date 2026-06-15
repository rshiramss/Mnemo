import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import type { Chunk } from '../types'
import { DEMO_REPO, DEMO_SCRIPT, type DemoBeat } from './script'

interface DerivedState {
  chunks: Chunk[]
  freshIds: Set<string>
  caption: string
  tag?: string
  toast: string | null
}

export interface DemoState extends DerivedState {
  active: boolean
  stepIndex: number
  totalSteps: number
  isFirst: boolean
  isLast: boolean
  start: () => void
  exit: () => void
  next: () => void
  prev: () => void
  restart: () => void
}

const DemoContext = createContext<DemoState | null>(null)

/** Pure fold: visible feed state after applying beats 0..stepIndex. */
function derive(beats: DemoBeat[], stepIndex: number, base: number): DerivedState {
  let list: Chunk[] = [] // display order, newest first
  const fresh = new Set<string>()
  let toast: string | null = null

  for (let i = 0; i <= stepIndex; i++) {
    const beat = beats[i]
    if (!beat) break
    const isCurrent = i === stepIndex
    if (isCurrent) toast = null

    for (const action of beat.actions) {
      if (action.kind === 'dedup') {
        if (isCurrent) toast = action.toast
        continue
      }
      if (action.kind === 'supersede') {
        list = list.map((c) =>
          c.status === 'active' && c.topic_key === action.chunk.topic_key
            ? { ...c, status: 'superseded', valid_to: new Date(base).toISOString() }
            : c,
        )
      }
      const chunk: Chunk = {
        ...action.chunk,
        repo: DEMO_REPO,
        status: 'active',
        created_at: new Date(base).toISOString(),
      }
      list = [chunk, ...list]
      if (isCurrent) fresh.add(chunk.id)
    }
  }

  // Stable, staggered timestamps so the feed reads naturally (newest = now).
  list = list.map((c, idx) => ({
    ...c,
    created_at: new Date(base - idx * 60_000).toISOString(),
  }))

  const beat = beats[stepIndex]
  return { chunks: list, freshIds: fresh, caption: beat?.caption ?? '', tag: beat?.tag, toast }
}

export function DemoProvider({ children }: { children: ReactNode }) {
  const [active, setActive] = useState(false)
  const [stepIndex, setStepIndex] = useState(0)
  // A base time captured per run so timeAgo() is stable across re-renders.
  const [base, setBase] = useState(() => Date.now())

  const totalSteps = DEMO_SCRIPT.length

  const start = useCallback(() => {
    setBase(Date.now())
    setStepIndex(0)
    setActive(true)
  }, [])
  const exit = useCallback(() => setActive(false), [])
  const next = useCallback(() => setStepIndex((i) => Math.min(totalSteps - 1, i + 1)), [totalSteps])
  const prev = useCallback(() => setStepIndex((i) => Math.max(0, i - 1)), [])
  const restart = useCallback(() => {
    setBase(Date.now())
    setStepIndex(0)
  }, [])

  // Presenter keyboard controls.
  useEffect(() => {
    if (!active) return
    const onKey = (e: KeyboardEvent) => {
      // Don't hijack typing in the live forms.
      const el = e.target as HTMLElement | null
      if (el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA')) return
      switch (e.key) {
        case ' ':
        case 'ArrowRight':
          e.preventDefault()
          next()
          break
        case 'ArrowLeft':
          e.preventDefault()
          prev()
          break
        case 'r':
        case 'R':
          restart()
          break
        case 'Escape':
          exit()
          break
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [active, next, prev, restart, exit])

  const derived = useMemo(() => derive(DEMO_SCRIPT, stepIndex, base), [stepIndex, base])

  const value: DemoState = {
    ...derived,
    active,
    stepIndex,
    totalSteps,
    isFirst: stepIndex === 0,
    isLast: stepIndex === totalSteps - 1,
    start,
    exit,
    next,
    prev,
    restart,
  }

  return <DemoContext.Provider value={value}>{children}</DemoContext.Provider>
}

export function useDemo(): DemoState {
  const ctx = useContext(DemoContext)
  if (!ctx) throw new Error('useDemo must be used within DemoProvider')
  return ctx
}
