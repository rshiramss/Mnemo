import type { Chunk, GuardResult } from '../types'
import { MEMORY_URL } from './config'
import { apiFetch, type ApiResult } from './client'

// Thin client over memory-core's locked contract. Every call is fail-open
// (apiFetch never throws); the hooks decide when to fall back to seed data.

function post<T>(path: string, body: unknown, timeout?: number): Promise<ApiResult<T>> {
  return apiFetch<T>(`${MEMORY_URL}${path}`, { method: 'POST', body: JSON.stringify(body) }, timeout)
}

/** GET /health — used by the connection indicator. */
export function health(): Promise<ApiResult<unknown>> {
  return apiFetch(`${MEMORY_URL}/health`, undefined, 2500)
}

/**
 * GET /chunks?repo=&limit= — list recent chunks for the feed.
 * NOTE: this read route is NOT part of the locked 5-endpoint contract. It is a
 * thin SELECT over knowledge_chunks that the feed needs (see plan). Until
 * Person B adds it, this fails and the feed falls back to seed.
 */
export function listChunks(repo: string, limit = 50): Promise<ApiResult<Chunk[]>> {
  const url = `${MEMORY_URL}/chunks?repo=${encodeURIComponent(repo)}&limit=${limit}`
  return apiFetch<Chunk[]>(url)
}

/** POST /guard/check {repo, text} -> {fire, reason, evidence} */
export function guardCheck(repo: string, text: string): Promise<ApiResult<GuardResult>> {
  return post<GuardResult>('/guard/check', { repo, text }, 8000)
}

/** POST /recall {repo, text} -> {block} */
export function recall(repo: string, text: string): Promise<ApiResult<{ block: string }>> {
  return post<{ block: string }>('/recall', { repo, text })
}

/** POST /capture {repo, messages, answer} — fire-and-forget. */
export function capture(
  repo: string,
  messages: unknown[],
  answer: string,
): Promise<ApiResult<unknown>> {
  return post('/capture', { repo, messages, answer })
}
