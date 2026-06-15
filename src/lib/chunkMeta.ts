import type { ChunkType } from '../types'

// Restrained, semantic palette instead of a 9-colour rainbow. Three tones only:
//   signal (green)  — binding choices the agent must respect
//   warn   (coral)  — dead-ends the guard exists to catch
//   info   (blue)   — discovered facts
//   neutral (gray)  — everything else, told apart by their label
export type Tone = 'signal' | 'warn' | 'info' | 'neutral'

export const TONE_COLOR: Record<Tone, string> = {
  signal: '#76b900',
  warn: '#ef8a6a',
  info: '#74a9d6',
  neutral: '#7c8a7d',
}

export interface ChunkTypeMeta {
  label: string
  tone: Tone
  blurb: string
}

export const CHUNK_META: Record<ChunkType, ChunkTypeMeta> = {
  decision: { label: 'decision', tone: 'signal', blurb: 'A binding choice, and why' },
  tried_and_failed: { label: 'dead-end', tone: 'warn', blurb: 'Something already tried and reverted' },
  finding: { label: 'finding', tone: 'info', blurb: 'A discovered fact' },
  convention: { label: 'convention', tone: 'neutral', blurb: 'An agreed rule or pattern' },
  state: { label: 'state', tone: 'neutral', blurb: 'Current status of the work' },
  question: { label: 'question', tone: 'neutral', blurb: 'An open, unresolved question' },
  reference: { label: 'reference', tone: 'neutral', blurb: 'A pointer to a resource' },
  context: { label: 'context', tone: 'neutral', blurb: 'Supporting background' },
  session_summary: { label: 'session', tone: 'neutral', blurb: 'A whole-session summary' },
}

export function metaFor(type: ChunkType): ChunkTypeMeta {
  return CHUNK_META[type] ?? { label: type, tone: 'neutral', blurb: '' }
}

export function colorFor(type: ChunkType): string {
  return TONE_COLOR[metaFor(type).tone]
}

/** Ordered for filter chips — demo-relevant first. */
export const CHUNK_TYPE_ORDER: ChunkType[] = [
  'decision',
  'tried_and_failed',
  'finding',
  'convention',
  'state',
  'context',
  'question',
  'reference',
  'session_summary',
]
