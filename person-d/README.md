# Mnemo — Demo Dashboard

The pitch surface for **Mnemo**, a local-only memory plane for agentic coding tools (Dell × NVIDIA GB10 hackathon). This frontend makes Mnemo's three behaviors visible in a single command-center view — no cloud, no egress, always demoable.

---

## What Mnemo Is

Mnemo sits between a coding agent and a local **memory-core** service. It watches coding sessions, extracts structured knowledge, injects relevant memory into each model turn, and blocks the agent from repeating known dead-ends or contradicting locked decisions.

| Behavior | What it does | Dashboard panel |
| --- | --- | --- |
| **Capture** | Extracts typed knowledge chunks from sessions (decisions, dead-ends, conventions, etc.) | Memory Feed |
| **Recall** | Selects and formats the most load-bearing memory to prepend to the model each turn | Recall Inspector |
| **Guard** | Two-stage similarity + judge check before the agent acts; fires when a proposal matches a dead-end or contradicts a decision | Guard Panel |

Everything runs in the browser against a local `memory-core` on the box. There are **no external runtime dependencies** — fonts are bundled, seed data ships with the build, and the UI **fail-opens** to fixtures when the backend is down. That keeps the "zero egress / unplug the cable" story honest.

---

## Architecture

```mermaid
flowchart TB
  subgraph browser["Browser (this repo)"]
    App["App.tsx"]
    Demo["DemoProvider / scripted walkthrough"]
    Hooks["Hooks: useConnection · useChunks · useRepo"]
    API["api/client.ts — fail-open fetch"]
    Seed["data/seed.ts — fixtures + simulators"]
    Panels["Memory Feed · Guard · Recall Inspector"]
  end

  subgraph backend["memory-core (separate service)"]
    Health["GET /health"]
    Chunks["GET /chunks"]
    Guard["POST /guard/check"]
    Recall["POST /recall"]
    Capture["POST /capture"]
  end

  App --> Demo
  App --> Hooks
  Hooks --> API
  Hooks --> Seed
  Panels --> Hooks
  Demo --> Panels

  API -->|"live mode"| Health
  API --> Chunks
  API --> Guard
  API --> Recall
  API -.->|"stubbed"| Capture

  Seed -->|"seed mode / fallback"| Panels
```

### Connection modes

The dashboard operates in one of two modes, driven by `GET /health`:

| Mode | Trigger | Data source |
| --- | --- | --- |
| **live** | `memory-core` responds to `/health` | Real API responses |
| **seed** | Backend unreachable, slow, or `/chunks` missing | Bundled fixtures in `src/data/seed.ts` |

Mode is polled every 5s (`HEALTH_INTERVAL`). Individual API calls also fail-open: if a live call errors, that panel falls back to seed for that request — the dashboard never crashes mid-demo.

### Layout (desktop)

```
┌─────────────────────────────────────────────────────────────┐
│  Header — repo selector · connection badge · run demo       │
├──────────────────────────┬──────────────────────────────────┤
│                          │  Guard Panel                     │
│  Memory Feed             │  (check form + event log)        │
│  (chunks, filters)       ├──────────────────────────────────┤
│                          │  Recall Inspector                │
│                          │  (query bar + injected block)    │
└──────────────────────────┴──────────────────────────────────┘
│  Footer — zero-egress indicator · hackathon badge             │
└─────────────────────────────────────────────────────────────┘
```

During the **Capture walkthrough**, the right column dims and a narration strip + presenter control bar replace the footer.

---

## Project structure

```
mnemo-Frontend/
├── index.html                 # Dark-mode shell, loads main.tsx
├── vite.config.ts             # Dev server on :5173, host: true
├── tailwind.config.js         # Design tokens (NVIDIA green accent)
├── .env.example               # VITE_MEMORY_URL template
├── scripts/
│   ├── shoot.mjs              # Playwright screenshots (dashboard QA)
│   ├── shoot-demo.mjs         # Playwright screenshots (walkthrough steps)
│   └── detail.mjs             # Additional capture script
└── src/
    ├── main.tsx               # React entry
    ├── App.tsx                # Shell: Header + 3 panels + demo chrome
    ├── types.ts               # Chunk, Guard, Recall shapes (mirror memory-core)
    ├── api/
    │   ├── config.ts          # MEMORY_URL, gate thresholds, poll intervals
    │   ├── client.ts          # Fail-open fetch wrapper (never throws)
    │   └── memory.ts          # health, listChunks, guardCheck, recall, capture
    ├── hooks/
    │   ├── useConnection.ts   # Health ping → live | seed
    │   ├── useChunks.ts       # Feed polling (live) or streaming (seed)
    │   └── useRepo.ts         # Active repo + repo list
    ├── data/
    │   └── seed.ts            # Fixtures, guard/recall simulators, stream pool
    ├── demo/
    │   ├── script.ts          # 7-beat Capture walkthrough definition
    │   └── useDemo.tsx        # DemoProvider, keyboard controls, state fold
    ├── lib/
    │   ├── chunkMeta.ts       # Chunk type labels, tones, filter order
    │   └── format.ts          # timeAgo, fmtScore, shortId helpers
    └── components/
        ├── Header.tsx
        ├── common/            # Card, Icon, StatusDot, ScoreBar, EmptyState
        ├── memory-feed/       # MemoryFeed, ChunkCard, FeedFilters, ChunkTypeBadge
        ├── guard-panel/       # GuardPanel, GuardCheckForm, GuardEventCard, …
        ├── recall-inspector/  # RecallInspector, QueryBar, RecallBlock
        └── demo/              # DemoBar, NarrationStrip
```

---

## Domain model

Types in `src/types.ts` mirror **memory-core's `knowledge_chunks` schema** and the locked endpoint contract. Do not add request fields the backend does not accept.

### Chunk types

| Type | Role | UI tone |
| --- | --- | --- |
| `decision` | Binding choice the agent must respect | signal (green) |
| `tried_and_failed` | Dead-end already tried and reverted | warn (coral) |
| `finding` | Discovered fact | info (blue) |
| `convention` | Agreed rule or pattern | neutral |
| `state` | Current status of the work | neutral |
| `context` | Supporting background | neutral |
| `question` | Open, unresolved question | neutral |
| `reference` | Pointer to a resource | neutral |
| `session_summary` | Whole-session summary | neutral |

### Chunk lifecycle

- **`status`**: `active` | `superseded`
- **`topic_key`**: Groups related chunks; supersession marks the prior active chunk with the same key as superseded (see demo beat 4)
- **Provenance**: `created_by`, `session_id`, `source_type`, `topic_tags`

### Guard gates (frozen)

Configured in `src/api/config.ts`:

- `SIM_GATE = 0.8` — similarity threshold for candidate matches
- `JUDGE_CONF_GATE = 0.7` — judge confidence threshold to fire

---

## Backend contract

Default base URL: `http://localhost:8090` (override with `VITE_MEMORY_URL`).

| Surface | Method | Request | Response |
| --- | --- | --- | --- |
| Connection | `GET /health` | — | any 2xx |
| Memory Feed | `GET /chunks?repo=&limit=` | query params | `Chunk[]` |
| Guard | `POST /guard/check` | `{ repo, text }` | `{ fire, reason, evidence }` |
| Recall | `POST /recall` | `{ repo, text }` | `{ block }` |
| Capture | `POST /capture` | `{ repo, messages, answer }` | *(stubbed in client)* |

> **Note:** `GET /chunks` is **not** part of the locked 5-endpoint contract — it is a thin `SELECT` over `knowledge_chunks` that the Feed needs. Until it exists, the Feed falls back to seed data. `/embed`, `/find_similar`, and `/capture` clients are stubbed in `src/api/memory.ts` for future wiring.

### Fail-open pattern

```ts
// api/client.ts — every call returns { ok, data?, error? }, never throws
const res = await guardCheck(repo, text)
event = res.ok && res.data
  ? { ...res.data, source: 'live' }
  : { ...simulateGuard(repo, text), source: 'seed' }
```

Poll intervals (`src/api/config.ts`):

- Feed: `POLL_INTERVAL = 3500` ms
- Health: `HEALTH_INTERVAL = 5000` ms

---

## Canonical demo scenario

The **`demo/payments`** repo is the locked scenario across guard, memory-core, and the pitch:

1. A naive webhook retry **double-charged** customers in production (`tried_and_failed`)
2. Team **decided** all retries must use an `Idempotency-Key` derived from the event id (`decision`, topic `payment-retry-strategy`)
3. Guard fires on queries like: *"I'll just add a retry loop that re-sends the failed charge…"*
4. Recall injects the dead-end + decision + supporting conventions

Other seed repos (`demo/checkout-web`, `demo/billing-api`) have lighter fixtures so repo switching is not empty.

Configure repos and fixtures in `src/data/seed.ts`.

---

## Capture walkthrough (presenter demo)

Click **run demo** in the header (or use during a pitch). A 7-beat scripted walkthrough in `src/demo/script.ts` demonstrates Capture quality:

| Step | Tag | What it shows |
| --- | --- | --- |
| 1 | session start | Empty feed, narration intro |
| 2 | extract · convention | Typed convention extracted |
| 3 | extract · dead-end | `tried_and_failed` captured |
| 4 | extract · decision | Early retry decision recorded |
| 5 | supersession | New decision supersedes old via `topic_key` |
| 6 | dedup | Near-duplicate dropped (toast, no new card) |
| 7 | provenance | Finding + reference with attribution |

State is **purely derived** by folding beats `0..stepIndex` — stepping forward/back is deterministic. Keyboard controls while active:

| Key | Action |
| --- | --- |
| `Space` / `→` | Next beat |
| `←` | Previous beat |
| `R` | Restart |
| `Esc` | Exit demo |

While the walkthrough runs, repo is pinned to `demo/payments` and the Memory Feed is driven by demo state instead of `useChunks`.

---

## Getting started

### Prerequisites

- Node.js 18+
- npm

### Install & run

```bash
npm install
npm run dev      # http://localhost:5173
```

Open the URL. With **no backend running**, the dashboard renders fully on bundled seed data — always demoable, including offline.

### Connect to live memory-core

```bash
cp .env.example .env
# edit VITE_MEMORY_URL if needed (default http://localhost:8090)
npm run dev
```

When `memory-core` answers `GET /health`, the header shows **connected** and panels switch to live data. Kill the backend mid-demo and it falls back to seed without errors.

### Build & preview

```bash
npm run build    # tsc -b && vite build → dist/
npm run preview  # serve dist/ on :4173
```

---

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_MEMORY_URL` | `http://localhost:8090` | Base URL for memory-core API |

Vite exposes only `VITE_*` vars to the client. Trailing slashes are stripped in `src/api/config.ts`.

---

## Design system

Dark command-center aesthetic tuned for projector demos:

- **Accent**: NVIDIA green `#76b900` — connection live, decisions, CTAs
- **Warn**: coral `#ef8a6a` — dead-ends, seed mode, guard fires
- **Info**: muted blue `#74a9d6` — findings
- **Fonts**: IBM Plex Sans (UI) + IBM Plex Mono (ids, scores) — self-hosted via `@fontsource`, never fetched at runtime
- **Motion**: staggered `reveal` on load, `flash` on new chunks, `breathe` on live indicators

Tokens live in `tailwind.config.js` and `src/index.css`.

---

## Visual QA scripts

Headless Playwright captures for regression / pitch assets (requires dev server running):

```bash
npm run dev   # in one terminal

node scripts/shoot.mjs              # dashboard states → .shots/
node scripts/shoot-demo.mjs         # walkthrough steps → .shots/demo-*.png
```

Optional base URL: `node scripts/shoot.mjs http://localhost:5173`

---

## Key design principles

1. **Fail-open everywhere** — A down or slow backend must never break the dashboard. Seed data is a first-class citizen, not an error state.
2. **Zero egress** — No CDN fonts, no analytics, no external APIs at runtime. The footer reinforces on-box inference.
3. **Contract alignment** — Types and API shapes match memory-core's locked contract; simulators in seed.ts mimic backend behavior for offline demos.
4. **Deterministic demo** — The Capture walkthrough uses a pure fold over scripted beats so presenters can step forward and back reliably.
5. **Typed memory, not transcripts** — The UI emphasizes chunk types, supersession, dedup, and provenance — Mnemo's differentiation from naive "memory."

---

## Stack

| Layer | Choice |
| --- | --- |
| Build | Vite 5 |
| UI | React 18 + TypeScript |
| Styling | Tailwind CSS 3 |
| Fonts | `@fontsource/ibm-plex-sans`, `@fontsource/ibm-plex-mono` |
| QA | Playwright (dev dependency, scripts only) |

---

## Related services

This repo is the **frontend only**. It expects a separate **memory-core** service (Person B's work) implementing the API contract above. Mnemo's proxy/agent integration that calls `/capture`, `/recall`, and `/guard/check` during real coding sessions lives outside this dashboard.
