// Single place the live backend URL is read. Switching seed -> live is purely
// an env change (VITE_MEMORY_URL), mirroring memory-core's env-only switchover.
const raw = (import.meta.env.VITE_MEMORY_URL as string | undefined) ?? 'http://localhost:8090'

export const MEMORY_URL = raw.replace(/\/+$/, '')

// Guard gates, frozen by the team. Shown in the UI next to similarity scores.
export const SIM_GATE = 0.8
export const JUDGE_CONF_GATE = 0.7

// How often the feed / connection poll the backend (ms).
export const POLL_INTERVAL = 3500
export const HEALTH_INTERVAL = 5000
