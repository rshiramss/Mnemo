# Mnemo Guard — NLI Stage Build Report (Person C, additive change)

Additive change on top of the completed guard/ package: a local NLI contradiction
check inserted between stage 1 (similarity) and stage 2 (LLM judge), plus a rigorous
2-stage-vs-3-stage comparison. **No existing behavior was rewritten.** `memory_client.py`,
the `/guard/check` route signature, and the rate limiter are untouched except as noted.

## Bottom line

We built the NLI stage, tested it (28/28 green), and ran a controlled comparison.
**The data says don't ship it on by default** → `ENABLE_NLI` default changed
`true → false`. This is a *validated negative result*, not a failure. Full reasoning
in **[NLI_COMPARISON.md](NLI_COMPARISON.md)**; one-line recommendation: *the 2-stage
judge-only pipeline is what should ship; NLI as currently framed (raw 3-way
contradiction score as corroboration) changes zero decisions with the current judge
and is unreliable for this task.*

## Test results

`HF_HUB_OFFLINE=1 python -m pytest -q` → **28 passed, 0 failed** (was 15 before this
session; +13 new). Includes one slow test that loads the **real** NLI model
(`test_real_model_contradiction_index`). All 15 previously-passing tests still pass.
Re-confirmed green after the Step 9 integration-comment pass and after the
`ENABLE_NLI` default flip.

New tests added:
- `test_config.py`: NLI defaults + env overrides (+2).
- `test_nli_client.py`: stub unit tests + softmax + real-model label-order verify (5).
- `test_guard_core_nli.py`: all four fire-rule branches + 2× `ENABLE_NLI`-off
  passthrough (6).
- `test_main.py`: updated the exact-evidence-key-set assertion to include `nli_score`.

## Files added / changed

| File | Status | What |
|------|--------|------|
| `nli_client.py` | **added** | Real `NLIClient` (single load, `contradiction_score` via `asyncio.to_thread`) + deterministic `StubNLIClient` test double. |
| `config.py` | changed | +4 NLI config values (`ENABLE_NLI`, `NLI_MODEL_NAME`, `NLI_CONTRADICTION_GATE`, `JUDGE_CONF_FLOOR`) + `_get_bool`; merged with B's frozen params. |
| `guard_core.py` | changed | New fire rule (additive); `nli_client` injected (optional); `nli_score` added to evidence. |
| `guard.py`, `guard_app.py` | changed | Merged endpoint (`guard.py`) and standalone dev endpoint (`guard_app.py`) can wire NLI; default keeps it disabled. |
| `judge_client.py`, `memory_client.py` | changed | INTEGRATION comments only (no behavior change). |
| `scripts/prefetch_nli_model.py` | **added** | Downloads the model to HF cache; `--offline-check` validates offline load. |
| `scripts/compare_pipelines.py` | **added** | 2-stage vs 3-stage comparison; metrics + per-item table + NLI-only diagnostic. |
| `tests/fixtures/nli_eval_set.json` | **added** | 14 hand-written labeled triples. |
| `tests/test_nli_client.py`, `tests/test_guard_core_nli.py` | **added** | See above. |
| `tests/test_config.py`, `tests/test_main.py` | changed | New assertions for the additions. |
| `requirements.txt` | changed | Documents `sentence-transformers` / `torch` as optional, only required when `ENABLE_NLI=true`. |
| `pytest.ini` | changed | Registered the `slow` marker. |
| `NLI_COMPARISON.md` | **added** | The comparison writeup + recommendation. |

## Evidence schema addition — FLAGGED FOR PERSON A (contract change)

Each evidence entry gains **one new additive field**:

```
"nli_score": float | null
```

- It is `null` when `ENABLE_NLI=false`, when no NLI client is injected, **or** when
  NLI was not run for that candidate. **Documented choice:** NLI is only invoked when
  it could change the outcome — i.e. the judge is borderline (`contradiction=True` and
  `JUDGE_CONF_FLOOR <= confidence < JUDGE_CONF_GATE`). If the judge already cleared the
  gate, fell below the floor, or said no-contradiction, NLI is skipped and `nli_score`
  is `null`. This minimizes model calls and keeps the field meaningful ("a number here
  means NLI actually weighed in").
- **No existing field was renamed or retyped.** The other six fields
  (`chunk_id`, `chunk_type`, `content_snippet`, `similarity`, `judge_confidence`,
  `judge_reason`) are unchanged. Person A only needs to tolerate the extra key.

## Label-order determination

`CONTRADICTION_INDEX = 0`, hardcoded as a named constant in `nli_client.py` with a
comment explaining the determination. Verified two independent ways (not guessed):

1. The model's own config: `id2label = {0: 'contradiction', 1: 'entailment',
   2: 'neutral'}`, `label2id = {'contradiction': 0, ...}`.
2. Empirically: a hand-written obvious-contradiction pair argmaxes to index 0; a
   hand-written obvious-entailment pair argmaxes to index 1. Config and argmax agree
   unambiguously. `CrossEncoder.predict` returns the 3 raw logits; we softmax them and
   take index 0 as the contradiction probability in [0,1]. This is asserted by
   `test_real_model_contradiction_index` against the real model. (If `NLI_MODEL_NAME`
   ever changes, this verification must be re-run.)

## Offline-cache confirmation

`scripts/prefetch_nli_model.py` downloaded `cross-encoder/nli-deberta-v3-small` to the
local HF cache while online. Re-running with `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1`
(`--offline-check`) loads the model from cache with **no network call** and produces
identical scores — simulating the unplugged-cable demo condition for this component.
The slow test and the comparison script both run under `HF_HUB_OFFLINE=1`.

## `ENABLE_NLI` default change

`true → false`. One-line reason: **validated negative result — see
[NLI_COMPARISON.md](NLI_COMPARISON.md).** The kill-switch and env override are intact;
`ENABLE_NLI=true` still works and is covered by tests. Tests that exercise the NLI-on
path set `ENABLE_NLI=true` explicitly rather than relying on the default.

## INTEGRATION-comment checklist (Step 9) — handoff

Every value below carries an inline `# INTEGRATION:` comment at its definition site.

| Location | Current | Replace with | Owner | Reason |
|----------|---------|--------------|-------|--------|
| `config.py` `MEMORY_URL` | `http://localhost:8090` | only for standalone `guard_app.py` dev mode | Person C | merged `/guard/check` uses in-process memory_adapter instead |
| `config.py` `LOCAL_MODEL_URL` | `""` | GB10 vLLM OpenAI URL (env) | GB10 / Person A | B's fail-open default: unset disables extraction + guard judge |
| `config.py` `ENABLE_NLI` | `False` | revisit once real judge wired | Person A | validated negative result (NLI_COMPARISON.md) |
| `config.py` `NLI_MODEL_NAME` | `cross-encoder/nli-deberta-v3-small` | confirm / replace | Person C | if changed, re-run label-order verification (`CONTRADICTION_INDEX` may differ) |
| `judge_client.py` `model="local"` | `"local"` | served GB10 model id | GB10 | placeholder sent as OpenAI `model` field |
| `memory_client.py` embedding dim | `1536` (doc only) | confirm real dim | Person B | not hardcoded/validated in client; doc + mock must match real embedder |

Port numbers (`:8090`, `:8001`) live only inside documented defaults, tests, and
explicitly-labeled mock servers — not in the merged `/guard/check` memory path.

## Hardcoded-value audit (Step 9)

Audited the merged guard modules (excluding the labeled mocks). **No unexplained magic
values remain.** Every literal is one of: (a) a documented config constant; (b) a
documented non-tunable mechanic already noted in REPORT.md (HTTP timeouts 30s/60s,
snippet length 280, `model="local"`, judge `temperature=0`, `reason="rate_limited"`);
or (c) newly added this session and itself config-driven, with the single exception of
`CONTRADICTION_INDEX = 0` — which is not a tunable but a **verified model fact**,
carrying a comment on how it was determined. Comments did not change behavior:
re-ran the full suite after the audit → 28 passed.

## Open questions / judgment calls (clearly labeled)

1. **JC-1 — NLI invoked only on borderline verdicts.** Choice documented above; the
   alternative (always call NLI and always populate `nli_score`) costs a model call
   per survivor for a number that can't change the outcome. Easy to flip if A wants
   `nli_score` always populated for observability.
2. **JC-2 — `nli_score: null` semantics overloaded.** `null` means "disabled OR not
   run." If A needs to distinguish those, we'd need a second flag; flagged rather than
   assumed.
3. **OQ-1 — real judge confidence distribution.** The whole 3-stage value proposition
   depends on the real GB10 judge producing borderline confidences in `[0.50, 0.70)`.
   The keyword mock never does, so the comparison is necessarily inconclusive for that
   regime (Root Cause #1 in NLI_COMPARISON.md). Re-run `compare_pipelines.py` against
   the real judge before final integration.
4. **OQ-2 — wrong NLI axis for half the task.** "Repeat a documented dead-end" is
   semantically entailment, not contradiction; NLI's contradiction index is blind to
   it. A future direction is using the **entailment** index for the dead-end-repeat
   subset. Flagged, not built — out of scope for this additive change.
