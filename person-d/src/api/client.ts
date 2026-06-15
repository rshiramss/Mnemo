// Fail-open fetch wrapper. By contract it NEVER throws — callers always get a
// result object and decide whether to fall back to seed data. This is the UI
// embodiment of the team's "fail-open" rule: a down/slow backend must never
// break the dashboard.

export interface ApiResult<T> {
  ok: boolean
  data?: T
  status?: number
  error?: string
}

const DEFAULT_TIMEOUT = 4000

export async function apiFetch<T>(
  url: string,
  init?: RequestInit,
  timeout = DEFAULT_TIMEOUT,
): Promise<ApiResult<T>> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeout)
  try {
    const res = await fetch(url, {
      ...init,
      signal: controller.signal,
      headers: {
        Accept: 'application/json',
        ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
        ...init?.headers,
      },
    })
    if (!res.ok) {
      return { ok: false, status: res.status, error: `HTTP ${res.status}` }
    }
    const contentType = res.headers.get('content-type') ?? ''
    const data = contentType.includes('application/json')
      ? ((await res.json()) as T)
      : ((await res.text()) as unknown as T)
    return { ok: true, data, status: res.status }
  } catch (err) {
    return {
      ok: false,
      error: err instanceof Error ? err.message : 'network error',
    }
  } finally {
    clearTimeout(timer)
  }
}
