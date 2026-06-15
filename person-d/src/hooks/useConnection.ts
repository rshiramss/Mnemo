import { useCallback, useEffect, useRef, useState } from 'react'
import { health } from '../api/memory'
import { HEALTH_INTERVAL, MEMORY_URL } from '../api/config'
import type { ConnectionMode } from '../types'

export interface ConnectionState {
  /** 'live' when memory-core responds to /health, else 'seed'. */
  mode: ConnectionMode
  /** navigator.onLine — drives the "zero-egress / offline" framing. */
  online: boolean
  backendUp: boolean
  memoryUrl: string
  lastChecked: number | null
  checking: boolean
  refresh: () => void
}

export function useConnection(): ConnectionState {
  const [backendUp, setBackendUp] = useState(false)
  const [online, setOnline] = useState(() =>
    typeof navigator !== 'undefined' ? navigator.onLine : true,
  )
  const [lastChecked, setLastChecked] = useState<number | null>(null)
  const [checking, setChecking] = useState(false)
  const mounted = useRef(true)

  const ping = useCallback(async () => {
    setChecking(true)
    const res = await health()
    if (!mounted.current) return
    setBackendUp(res.ok)
    setLastChecked(Date.now())
    setChecking(false)
  }, [])

  useEffect(() => {
    mounted.current = true
    ping()
    const t = setInterval(ping, HEALTH_INTERVAL)
    const onOnline = () => setOnline(true)
    const onOffline = () => setOnline(false)
    window.addEventListener('online', onOnline)
    window.addEventListener('offline', onOffline)
    return () => {
      mounted.current = false
      clearInterval(t)
      window.removeEventListener('online', onOnline)
      window.removeEventListener('offline', onOffline)
    }
  }, [ping])

  return {
    mode: backendUp ? 'live' : 'seed',
    online,
    backendUp,
    memoryUrl: MEMORY_URL,
    lastChecked,
    checking,
    refresh: ping,
  }
}
