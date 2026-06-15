// Mirrors memory-core's knowledge_chunks schema + the locked endpoint contract.
// Keep these shapes aligned with the "Mnemo" ContextCloud KB — do not invent
// request fields that the backend doesn't accept.

export type ChunkType =
  | 'decision'
  | 'finding'
  | 'convention'
  | 'state'
  | 'question'
  | 'reference'
  | 'context'
  | 'tried_and_failed'
  | 'session_summary'

export type ChunkStatus = 'active' | 'superseded'

export interface Chunk {
  id: string
  repo: string
  content: string
  chunk_type: ChunkType
  topic_tags: string[]
  status: ChunkStatus
  topic_key?: string | null
  session_id?: string | null
  created_by?: string | null
  source_type?: string | null
  related_chunk_ids?: string[]
  valid_from?: string | null
  valid_to?: string | null
  created_at: string
}

/** A match returned by /find_similar or surfaced inside guard evidence. */
export interface Match {
  id: string
  content: string
  chunk_type: ChunkType
  session_id?: string | null
  similarity: number
}

/** Evidence is intentionally permissive — guard versions evolve (judge, NLI). */
export interface GuardEvidence {
  matches?: Match[]
  judge_confidence?: number | null
  nli_score?: number | null
  sim_gate?: number
  judge_conf_gate?: number
  rate_limited?: boolean
  [key: string]: unknown
}

/** POST /guard/check {repo, text} -> {fire, reason, evidence} */
export interface GuardResult {
  fire: boolean
  reason: string
  evidence: GuardEvidence
}

/** A guard check rendered in the session log. */
export interface GuardEvent extends GuardResult {
  id: string
  repo: string
  query: string
  at: string
  source: 'live' | 'seed'
}

/** POST /recall {repo, text} -> {block} */
export interface RecallResult {
  block: string
  source: 'live' | 'seed'
}

export type DataSource = 'live' | 'seed'

export type ConnectionMode = 'live' | 'seed'
