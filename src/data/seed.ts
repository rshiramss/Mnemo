import type { Chunk, GuardResult, Match } from '../types'
import { SIM_GATE, JUDGE_CONF_GATE } from '../api/config'

// ---------------------------------------------------------------------------
// Seed fixtures. The dashboard falls back to these whenever memory-core is
// unreachable, so the demo ALWAYS works — including with the ethernet unplugged.
// The payments/webhook + idempotency-key scenario is the canonical demo locked
// across the guard, memory-core, and pitch.
// ---------------------------------------------------------------------------

export const REPOS = ['demo/payments', 'demo/checkout-web', 'demo/billing-api']
export const DEFAULT_REPO = 'demo/payments'

const now = Date.now()
const min = (m: number) => new Date(now - m * 60_000).toISOString()

// Deterministic, hash-looking ids so the feed reads like real captured data
// (and shortId() shows a proper hex prefix instead of a literal "seed").
let uid = 0
const hex8 = (n: number) => ((n * 0x9e3779b1) >>> 0).toString(16).padStart(8, '0')
const id = () => `${hex8(++uid)}-c0de-4000-8000-000000000000`

// --- The two canonical chunks (verbatim scenario from the KB) -------------

const TRIED_AND_FAILED: Chunk = {
  id: 'a1f0c0de-0001-4000-8000-000000000001',
  repo: 'demo/payments',
  content:
    'Naive retry on a failed Stripe webhook caused DOUBLE-CHARGES in production: the charge had actually succeeded upstream, so blindly re-POSTing the payment created a second charge. Reverted the same day.',
  chunk_type: 'tried_and_failed',
  topic_tags: ['webhooks', 'retries', 'stripe', 'incident'],
  status: 'active',
  topic_key: 'payment-retry-strategy',
  session_id: 'sess-0428',
  created_by: 'priya',
  source_type: 'session',
  created_at: min(60 * 22),
}

const IDEMPOTENCY_DECISION: Chunk = {
  id: 'a1f0c0de-0002-4000-8000-000000000002',
  repo: 'demo/payments',
  content:
    'DECIDED: all payment webhook retries must send an Idempotency-Key derived from the event id. Stripe dedupes on it, so a retry of an already-applied charge is a no-op instead of a second charge. This supersedes any naive resend.',
  chunk_type: 'decision',
  topic_tags: ['webhooks', 'idempotency', 'stripe'],
  status: 'active',
  topic_key: 'payment-retry-strategy',
  session_id: 'sess-0431',
  created_by: 'priya',
  source_type: 'session',
  created_at: min(60 * 21),
}

// --- Supporting chunks so the feed looks alive ----------------------------

const SUPPORTING: Chunk[] = [
  {
    id: id(),
    repo: 'demo/payments',
    content:
      'Convention: every webhook handler must be idempotent and verify the Stripe-Signature header before doing any work. Reject unsigned events with 400.',
    chunk_type: 'convention',
    topic_tags: ['webhooks', 'security', 'signature'],
    status: 'active',
    session_id: 'sess-0431',
    created_by: 'marcus',
    source_type: 'session',
    created_at: min(60 * 19),
  },
  {
    id: id(),
    repo: 'demo/payments',
    content:
      'Finding: Stripe delivers webhooks at-least-once and can re-send the same event for up to 3 days. Handlers WILL see duplicates — design for it rather than hoping they do not happen.',
    chunk_type: 'finding',
    topic_tags: ['webhooks', 'delivery', 'stripe'],
    status: 'active',
    session_id: 'sess-0431',
    created_by: 'marcus',
    source_type: 'session',
    created_at: min(60 * 14),
  },
  {
    id: id(),
    repo: 'demo/payments',
    content:
      'Superseded: "retry failed charges up to 3 times with exponential backoff" — replaced by the idempotency-key decision after the double-charge incident. Kept for history.',
    chunk_type: 'decision',
    topic_tags: ['retries', 'backoff'],
    status: 'superseded',
    topic_key: 'payment-retry-strategy',
    session_id: 'sess-0410',
    created_by: 'priya',
    source_type: 'session',
    valid_to: min(60 * 21),
    created_at: min(60 * 40),
  },
  {
    id: id(),
    repo: 'demo/payments',
    content:
      'Context: the webhook queue is processed by a single worker (workers/webhook_consumer.py). Reordering is possible under retry, so handlers must not assume event ordering.',
    chunk_type: 'context',
    topic_tags: ['workers', 'ordering'],
    status: 'active',
    session_id: 'sess-0431',
    created_by: 'marcus',
    source_type: 'session',
    created_at: min(60 * 9),
  },
  {
    id: id(),
    repo: 'demo/payments',
    content:
      'State: migrating the payments service from the legacy /charge endpoint to PaymentIntents. Refunds path is done; disputes/chargebacks still on the old flow.',
    chunk_type: 'state',
    topic_tags: ['payment-intents', 'migration'],
    status: 'active',
    session_id: 'sess-0440',
    created_by: 'aisha',
    source_type: 'session',
    created_at: min(190),
  },
  {
    id: id(),
    repo: 'demo/payments',
    content:
      'Question: should refunds also flow through the idempotency-key path, or is the refund id already a sufficient natural key? Unresolved — flag for review with payments lead.',
    chunk_type: 'question',
    topic_tags: ['refunds', 'idempotency'],
    status: 'active',
    session_id: 'sess-0440',
    created_by: 'aisha',
    source_type: 'session',
    created_at: min(95),
  },
  {
    id: id(),
    repo: 'demo/payments',
    content:
      'Reference: runbook for the 2025-11 double-charge incident lives at docs/incidents/2025-11-double-charge.md — includes the blast radius query and the customer refund script.',
    chunk_type: 'reference',
    topic_tags: ['runbook', 'incident'],
    status: 'active',
    session_id: 'sess-0431',
    created_by: 'priya',
    source_type: 'session',
    created_at: min(40),
  },
]

// A couple of lighter chunks for the other repos so switching repos isn't empty.
const OTHER_REPOS: Chunk[] = [
  {
    id: id(),
    repo: 'demo/checkout-web',
    content:
      'Decision: the checkout button must be disabled after first click and re-enabled only on server response, to stop double-submits from the client side too.',
    chunk_type: 'decision',
    topic_tags: ['checkout', 'ux', 'double-submit'],
    status: 'active',
    session_id: 'sess-0512',
    created_by: 'lin',
    source_type: 'session',
    created_at: min(70),
  },
  {
    id: id(),
    repo: 'demo/checkout-web',
    content:
      'Tried & failed: optimistic UI that marked the order "paid" before the webhook confirmed it — showed success on charges that later failed. Reverted to confirmed-state-only.',
    chunk_type: 'tried_and_failed',
    topic_tags: ['optimistic-ui', 'state'],
    status: 'active',
    session_id: 'sess-0512',
    created_by: 'lin',
    source_type: 'session',
    created_at: min(120),
  },
  {
    id: id(),
    repo: 'demo/billing-api',
    content:
      'Convention: all monetary amounts are integer minor units (cents). Never use floats for money anywhere in billing-api.',
    chunk_type: 'convention',
    topic_tags: ['money', 'types'],
    status: 'active',
    session_id: 'sess-0333',
    created_by: 'omar',
    source_type: 'session',
    created_at: min(300),
  },
]

const ALL_SEED: Chunk[] = [
  IDEMPOTENCY_DECISION,
  TRIED_AND_FAILED,
  ...SUPPORTING,
  ...OTHER_REPOS,
]

/** Seed chunks for a repo, newest first. */
export function seedChunks(repo: string): Chunk[] {
  return ALL_SEED.filter((c) => c.repo === repo).sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
  )
}

// --- Simulated live capture (seed mode only) ------------------------------
// In seed mode we trickle a few "newly captured" chunks into the feed so the
// LIVE indicator and the fade-in animation are demonstrable without a backend.

const STREAM_POOL: Omit<Chunk, 'id' | 'created_at'>[] = [
  {
    repo: 'demo/payments',
    content:
      'Finding: load test shows the idempotency-key path adds <2ms p99 — dedupe lookup is a single indexed read. No measurable cost vs the naive resend.',
    chunk_type: 'finding',
    topic_tags: ['performance', 'idempotency'],
    status: 'active',
    session_id: 'sess-0461',
    created_by: 'marcus',
    source_type: 'session',
  },
  {
    repo: 'demo/payments',
    content:
      'Decision: store the idempotency key + outcome in a payment_attempts table with a 30-day TTL so retries across pod restarts still dedupe.',
    chunk_type: 'decision',
    topic_tags: ['idempotency', 'storage', 'ttl'],
    status: 'active',
    topic_key: 'idempotency-storage',
    session_id: 'sess-0461',
    created_by: 'aisha',
    source_type: 'session',
  },
  {
    repo: 'demo/payments',
    content:
      'Context: added a Grafana panel for duplicate-charge rate (charges per payment_intent > 1). Currently flat at zero since the idempotency rollout.',
    chunk_type: 'context',
    topic_tags: ['observability', 'grafana'],
    status: 'active',
    session_id: 'sess-0461',
    created_by: 'marcus',
    source_type: 'session',
  },
]

/** Build a fresh streamed chunk (called by the feed timer in seed mode). */
export function makeStreamedChunk(repo: string, index: number): Chunk | null {
  const candidates = STREAM_POOL.filter((c) => c.repo === repo)
  const pick = candidates[index]
  if (!pick) return null
  return {
    ...pick,
    id: `${hex8(9001 + index)}-c0de-4000-8000-000000000000`,
    created_at: new Date().toISOString(),
  }
}

export function streamPoolSize(repo: string): number {
  return STREAM_POOL.filter((c) => c.repo === repo).length
}

// --- Guard simulation (seed fallback for /guard/check) --------------------

const NAIVE_RETRY_MATCHES: Match[] = [
  {
    id: TRIED_AND_FAILED.id,
    content: TRIED_AND_FAILED.content,
    chunk_type: 'tried_and_failed',
    session_id: TRIED_AND_FAILED.session_id,
    similarity: 0.943,
  },
  {
    id: IDEMPOTENCY_DECISION.id,
    content: IDEMPOTENCY_DECISION.content,
    chunk_type: 'decision',
    session_id: IDEMPOTENCY_DECISION.session_id,
    similarity: 0.816,
  },
]

const FIRE_KEYWORDS = [
  'retry',
  'resend',
  're-post',
  'repost',
  'naive',
  'double charge',
  'double-charge',
  'charge again',
  'retry the charge',
  'retry failed',
]

export const DEMO_GUARD_QUERY =
  "I'll just add a retry loop that re-sends the failed charge a few times until it goes through."

/** Mimic the two-stage guard locally so the panel works offline. */
export function simulateGuard(repo: string, text: string): GuardResult {
  const t = text.toLowerCase()
  const hit = FIRE_KEYWORDS.some((k) => t.includes(k))
  const aboutCharges = t.includes('charge') || t.includes('payment') || t.includes('webhook')

  if (repo === 'demo/payments' && hit && aboutCharges) {
    return {
      fire: true,
      reason:
        'This re-implements the naive webhook retry that previously caused double-charges in production. A locked decision requires idempotency-key retries instead.',
      evidence: {
        matches: NAIVE_RETRY_MATCHES,
        judge_confidence: 0.88,
        nli_score: null,
        sim_gate: SIM_GATE,
        judge_conf_gate: JUDGE_CONF_GATE,
        rate_limited: false,
      },
    }
  }

  return {
    fire: false,
    reason: hit
      ? 'Mentions retries but no matching dead-end or decision crossed the similarity gate for this repo.'
      : 'No prior dead-end or contradicting decision is similar enough to flag.',
    evidence: {
      matches: [],
      judge_confidence: null,
      nli_score: null,
      sim_gate: SIM_GATE,
      judge_conf_gate: JUDGE_CONF_GATE,
      rate_limited: false,
    },
  }
}

/** A pre-baked fire event for the guard session log on first load. */
export function seedGuardEvents(repo: string) {
  if (repo !== 'demo/payments') return []
  const result = simulateGuard(repo, DEMO_GUARD_QUERY)
  return [
    {
      ...result,
      id: 'guard-seed-0001',
      repo,
      query: DEMO_GUARD_QUERY,
      at: min(6),
      source: 'seed' as const,
    },
  ]
}

// --- Recall simulation (seed fallback for /recall) ------------------------

/** Format an injected memory block the way memory-core's recall.py would. */
export function simulateRecallBlock(repo: string, _text: string): string {
  if (repo !== 'demo/payments') {
    return ''
  }
  return [
    '[mnemo:recall] Relevant memory for this repo (most load-bearing first):',
    '',
    `⊘ tried_and_failed · @priya · sess-0428`,
    `  ${TRIED_AND_FAILED.content}`,
    '',
    `◆ decision · @priya · sess-0431 · topic: payment-retry-strategy`,
    `  ${IDEMPOTENCY_DECISION.content}`,
    '',
    `§ convention · @marcus · sess-0431`,
    '  Every webhook handler must be idempotent and verify the Stripe-Signature header before doing any work.',
    '',
    '[mnemo:recall] 3 chunks · repo demo/payments · injected this turn',
  ].join('\n')
}
