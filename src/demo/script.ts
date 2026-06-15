import type { Chunk } from '../types'

// ---------------------------------------------------------------------------
// Scripted "Capture" demo. Each beat is a caption + a list of actions applied
// to the feed. Visible state is derived by folding beats 0..stepIndex, so
// stepping forward/back is deterministic (no imperative animation to unwind).
// On-thesis per the KB: Mnemo's bet is capture QUALITY + supersession, so the
// arc shows typed extraction, a live supersession, a dedup skip, and provenance.
// ---------------------------------------------------------------------------

export const DEMO_REPO = 'demo/payments'

type SeedChunk = Omit<Chunk, 'repo' | 'status' | 'created_at'>

export type DemoAction =
  | { kind: 'add'; chunk: SeedChunk }
  /** Add a new chunk and mark the prior active chunk with the same topic_key superseded. */
  | { kind: 'supersede'; chunk: SeedChunk }
  /** No new card — a near-duplicate was recognised and dropped. Shows a toast. */
  | { kind: 'dedup'; toast: string }

export interface DemoBeat {
  id: string
  caption: string
  /** Short label under the step counter, e.g. "extract · convention". */
  tag?: string
  actions: DemoAction[]
}

export const DEMO_SCRIPT: DemoBeat[] = [
  {
    id: 'intro',
    caption: 'A developer is debugging payment webhooks in demo/payments. Mnemo watches the session — locally.',
    tag: 'session start',
    actions: [],
  },
  {
    id: 'convention',
    caption: 'Mnemo extracts a typed convention from the conversation — not a raw transcript, a structured memory.',
    tag: 'extract · convention',
    actions: [
      {
        kind: 'add',
        chunk: {
          id: 'demo-c1',
          content:
            'Every webhook handler must verify the Stripe-Signature header before doing any work, and reject unsigned events with 400.',
          chunk_type: 'convention',
          topic_tags: ['webhooks', 'security', 'signature'],
          session_id: 'sess-0431',
          created_by: 'marcus',
          source_type: 'session',
        },
      },
    ],
  },
  {
    id: 'deadend',
    caption: 'A dead-end gets remembered: the naive retry that double-charged customers in production.',
    tag: 'extract · dead-end',
    actions: [
      {
        kind: 'add',
        chunk: {
          id: 'demo-c2',
          content:
            'Naive retry on a failed Stripe webhook caused DOUBLE-CHARGES in production — the charge had already succeeded upstream, so re-POSTing created a second charge. Reverted same day.',
          chunk_type: 'tried_and_failed',
          topic_tags: ['webhooks', 'retries', 'incident'],
          topic_key: 'payment-retry-strategy',
          session_id: 'sess-0428',
          created_by: 'priya',
          source_type: 'session',
        },
      },
    ],
  },
  {
    id: 'decision-v1',
    caption: 'An early decision is recorded for how to retry — tagged with a topic so Mnemo can track how it evolves.',
    tag: 'extract · decision',
    actions: [
      {
        kind: 'add',
        chunk: {
          id: 'demo-c3',
          content: 'Retry failed charges up to 3 times with exponential backoff.',
          chunk_type: 'decision',
          topic_tags: ['retries', 'backoff'],
          topic_key: 'payment-retry-strategy',
          session_id: 'sess-0429',
          created_by: 'priya',
          source_type: 'session',
        },
      },
    ],
  },
  {
    id: 'supersede',
    caption:
      'A better decision arrives and SUPERSEDES the old one — exactly one stays active per topic. Stale memory reading as current is the failure mode that kills naive memory; Mnemo handles it.',
    tag: 'supersession',
    actions: [
      {
        kind: 'supersede',
        chunk: {
          id: 'demo-c4',
          content:
            'DECIDED: all payment webhook retries must send an Idempotency-Key derived from the event id. Stripe dedupes on it, so retrying an already-applied charge is a no-op instead of a second charge.',
          chunk_type: 'decision',
          topic_tags: ['webhooks', 'idempotency', 'stripe'],
          topic_key: 'payment-retry-strategy',
          session_id: 'sess-0431',
          created_by: 'priya',
          source_type: 'session',
        },
      },
    ],
  },
  {
    id: 'dedup',
    caption:
      'The same signature rule comes up again — Mnemo recognises the near-duplicate and drops it. No bloat, no drift.',
    tag: 'dedup',
    actions: [{ kind: 'dedup', toast: 'deduplicated — near-identical chunk dropped (0.96 ≥ 0.95)' }],
  },
  {
    id: 'provenance',
    caption:
      'Every chunk keeps who said it and why — provenance and reasoning, not just text. Six typed, deduped, attributed memories captured this session, all on the box.',
    tag: 'provenance',
    actions: [
      {
        kind: 'add',
        chunk: {
          id: 'demo-c5',
          content:
            'Finding: Stripe delivers webhooks at-least-once and re-sends the same event for up to 3 days — handlers WILL see duplicates, so design for it.',
          chunk_type: 'finding',
          topic_tags: ['webhooks', 'delivery'],
          session_id: 'sess-0431',
          created_by: 'marcus',
          source_type: 'session',
        },
      },
      {
        kind: 'add',
        chunk: {
          id: 'demo-c6',
          content:
            'Runbook for the 2025-11 double-charge incident: docs/incidents/2025-11-double-charge.md (blast-radius query + customer refund script).',
          chunk_type: 'reference',
          topic_tags: ['runbook', 'incident'],
          session_id: 'sess-0431',
          created_by: 'priya',
          source_type: 'session',
        },
      },
    ],
  },
]
