import { useEffect, useRef, useState } from 'react'
import type { Chunk, DataSource, ConnectionMode } from '../types'
import { listChunks } from '../api/memory'
import { POLL_INTERVAL } from '../api/config'
import { makeStreamedChunk, seedChunks, streamPoolSize } from '../data/seed'

export interface ChunksState {
  chunks: Chunk[]
  source: DataSource
  loading: boolean
  /** ids added since the previous render — used to flash-animate new cards. */
  freshIds: Set<string>
}

const STREAM_STEP = 6500 // ms between simulated captures in seed mode

/**
 * Feeds the Memory Feed. In live mode it polls /chunks. In seed mode it serves
 * the bundled fixtures and trickles in a few "captured" chunks so the LIVE
 * indicator is demonstrable with no backend.
 */
export function useChunks(repo: string, mode: ConnectionMode): ChunksState {
  const [chunks, setChunks] = useState<Chunk[]>([])
  const [source, setSource] = useState<DataSource>('seed')
  const [loading, setLoading] = useState(true)
  const [freshIds, setFreshIds] = useState<Set<string>>(new Set())
  const knownIds = useRef<Set<string>>(new Set())

  // Reset when the repo changes.
  useEffect(() => {
    knownIds.current = new Set()
    setFreshIds(new Set())
    setLoading(true)
  }, [repo])

  // Live polling.
  useEffect(() => {
    if (mode !== 'live') return
    let active = true

    const poll = async () => {
      const res = await listChunks(repo)
      if (!active) return
      if (res.ok && Array.isArray(res.data)) {
        const sorted = [...res.data].sort(
          (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
        )
        markFresh(sorted, knownIds, setFreshIds)
        setChunks(sorted)
        setSource('live')
        setLoading(false)
      } else {
        // Live mode but this read route isn't available — fall back to seed.
        const seeded = seedChunks(repo)
        markFresh(seeded, knownIds, setFreshIds)
        setChunks(seeded)
        setSource('seed')
        setLoading(false)
      }
    }

    poll()
    const t = setInterval(poll, POLL_INTERVAL)
    return () => {
      active = false
      clearInterval(t)
    }
  }, [repo, mode])

  // Seed mode with simulated streaming.
  useEffect(() => {
    if (mode === 'live') return
    const base = seedChunks(repo)
    markFresh(base, knownIds, setFreshIds)
    setChunks(base)
    setSource('seed')
    setLoading(false)

    let streamed = 0
    const total = streamPoolSize(repo)
    if (total === 0) return

    const t = setInterval(() => {
      const next = makeStreamedChunk(repo, streamed)
      streamed += 1
      if (!next) {
        clearInterval(t)
        return
      }
      setChunks((prev) => {
        if (prev.some((c) => c.id === next.id)) return prev
        return [next, ...prev]
      })
      setFreshIds(new Set([next.id]))
      knownIds.current.add(next.id)
      if (streamed >= total) clearInterval(t)
    }, STREAM_STEP)

    return () => clearInterval(t)
  }, [repo, mode])

  return { chunks, source, loading, freshIds }
}

function markFresh(
  next: Chunk[],
  knownIds: { current: Set<string> },
  setFreshIds: (s: Set<string>) => void,
) {
  const firstRun = knownIds.current.size === 0
  const fresh = new Set<string>()
  for (const c of next) {
    if (!knownIds.current.has(c.id)) {
      if (!firstRun) fresh.add(c.id)
      knownIds.current.add(c.id)
    }
  }
  if (fresh.size > 0) setFreshIds(fresh)
}
