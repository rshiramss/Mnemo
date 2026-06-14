# Mnemo Guard — Build Report (Person C)

Status: **complete, all validations green.** Built to the locked interface
contract and tuning constants exactly; no scope added (no access-control, no
proxy/OpenShell integration).

## Files created

| File | Purpose |
|------|---------|
| `guard/config.py` | Single source of all tunables; reads env vars with documented defaults. |
| `guard/memory_client.py` | Async client for B's memory-core (`/embed`, `/find_similar`). |
| `guard/judge_client.py` | Async client for the local LLM judge; temp=0; robust JSON parsing (markdown fences tolerated). |
| `guard/guard_core.py` | The two-stage pipeline + in-memory per-repo rate limiter; clients injected. |
| `guard/main.py` | FastAPI app exposing `POST /guard/check` (the locked contract) + `/health`. |
| `mock_memory_server.py` | **TEMPORARY MOCK** of B's memory-core. |
| `mock_judge_server.py` | **TEMPORARY MOCK** of the GB10 local judge. |
| `tests/fixtures/seed_chunks.json` | The two demo seed chunks (payment-retry-strategy). |
| `tests/test_*.py` | Unit + endpoint + e2e tests. |
| `INTEGRATION.md` | How A calls us, env-var switchover, standalone run. |
| `requirements.txt`, `pytest.ini` | Repro + test config. |

## Test results

`python -m pytest -q` → **15 passed, 0 failed, 0 skipped, 0 flaky** (1 benign
warning: Starlette notes the TestClient httpx backend is deprecated — cosmetic).

Coverage by step:
- Step 1 config: defaults + env overrides (2).
- Step 2 memory_client: request shape + response parse for both endpoints (2).
- Step 3 judge_client: clean JSON, markdown-fenced JSON, request shape (3).
- Step 4 guard_core: (a) nothing above SIM_GATE→no fire, (b) above sim but low
  confidence→no fire, (c) above both→fire with correct evidence, (d) rate-limit
  blocks 2nd fire within 60s, independent per repo (1 multi-assert test).
- Step 5 main: fire + no-fire contract shapes via TestClient (2).
- Step 7 e2e: live mock servers, contradiction fires (both seeds as evidence,
  reason references idempotency), unrelated does not fire (2).

## Hardcoded-values audit

Confirmed: **no tunable/business values live outside `config.py` and the two
explicitly-labeled mock servers.** All gates, URLs, types, and `max_matches`
flow from `config.py`. Remaining literals in production code are non-tunable
mechanics, not config: HTTP timeouts (30s/60s), the judge `model="local"`
placeholder string, and the evidence `content_snippet` truncation length (280).
See judgment calls below.

## Judgment calls / things for you to review

1. **`MAX_MATCHES` (=8) added to config.** The contract's `find_similar` takes
   `max_matches` but the spec's tuning-constants block didn't name a value. I
   put it in `config.py` (default 8, matching the team's frozen top-K 8) rather
   than hardcoding it. Change the default if B expects something else.
2. **Mock embedding uses concept-normalization, not raw bag-of-words.** A pure
   lexical embedding scored the genuinely-related demo texts at only ~0.37–0.43
   cosine — below the locked `SIM_GATE=0.80` — so the e2e fire case could never
   pass while a real semantic embedder *would* score them ~0.85+. So the mock
   normalizes words to a small domain concept vocabulary before hashing
   (payment/charge→payment, idempotent/idempotency→idempotency, …), giving
   0.943 / 0.816 for the related candidate and 0.0 for the unrelated one. The
   gate is genuinely exercised; this concept table is purely a mock artifact and
   disappears when `MEMORY_URL` points at B's real embedder. **Flagging because
   it's a deviation from "simple cosine over fake vectors" — done to honor both
   the locked SIM_GATE and the required fire=true demo.**
3. **Judge fires on BOTH seed chunks** in the demo (the candidate text mentions
   retry+payment+"without idempotency", which the keyword mock matches against
   both the tried_and_failed and the decision chunk). Evidence therefore lists
   both seeds; `reason` comes from the highest-confidence one (tie → first).
   Matches the spec's "evidence includes both seeded chunks appropriately." The
   real LLM judge will make its own per-chunk call and may differ.
4. **`reason="rate_limited"`** is used on a suppressed fire so callers can
   distinguish "nothing found" (`reason=""`) from "would have fired but
   throttled". Not specified; easy to change to `""` if A prefers.
5. **Non-tunable literals** (timeouts 30/60s, `model="local"`, snippet length
   280) left inline as mechanics. Promote any to `config.py` if you'd rather.

## Open questions for B / A

- B: exact field names in each `find_similar` match — I read `chunk_id`,
  `chunk_type`, `content`, `similarity`. Confirm these match the real payload.
- The judge `model` name to send to the GB10 vLLM (`/chat/completions` `model`
  field) — currently `"local"`. What's the served model id?
- A: is `reason="rate_limited"` on no-fire acceptable, or should it be `""`?
