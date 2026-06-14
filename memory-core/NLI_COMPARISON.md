# NLI Pipeline Comparison — 2-stage vs 3-stage

**Bottom line: ship the 2-stage (judge-only) pipeline; set `ENABLE_NLI=false`.**
This is a *validated negative result* — we built the NLI stage, tested it
rigorously, and the data says it does not improve this pipeline and would risk
false positives if it ever became load-bearing. The code path remains present and
fully tested for future re-evaluation against a real LLM judge.

Reproduce: `HF_HUB_OFFLINE=1 python scripts/compare_pipelines.py`

## Methodology

- **Eval set:** `tests/fixtures/nli_eval_set.json` — 14 hand-written
  `(chunk_content, candidate_text, expected_fire)` triples: clear contradictions
  (repeat a `tried_and_failed`, or violate a `decision`), related-but-compatible
  pairs (candidate correctly follows the decision), and clearly unrelated pairs.
  Deliberately includes cases NLI is expected to get wrong (negation traps,
  domain-causal language) so the comparison is not rigged in NLI's favor.
- **What's compared, per item:**
  - **2-stage (shipped):** `fire = contradiction AND judge_conf >= JUDGE_CONF_GATE(0.70)`
  - **3-stage (new):** the 2-stage rule **OR** `(contradiction AND judge_conf >=
    JUDGE_CONF_FLOOR(0.50) AND nli_score >= NLI_CONTRADICTION_GATE(0.70))`
- **Judge:** the existing deterministic **keyword mock** (`mock_judge_server._decide`),
  the same consistent baseline used elsewhere.
- **NLI:** the **real** `cross-encoder/nli-deberta-v3-small`, loaded from local HF
  cache (no network). This is the whole point — testing whether *real* local NLI
  adds signal on top of the judge we actually have.
- **Stage 1** is neutralized (all curated pairs treated as survivors); we are
  comparing stage-2 vs stage-2+NLI, not re-testing similarity.

## Metrics

| Pipeline | accuracy | precision | recall | F1 | tp/fp/fn/tn |
|----------|---------:|----------:|-------:|---:|:-----------:|
| 2-stage (judge only)   | 0.429 | 0.500 | 0.125 | 0.200 | 1/1/7/5 |
| 3-stage (judge + NLI)  | 0.429 | 0.500 | 0.125 | 0.200 | 1/1/7/5 |

**The two pipelines are identical — NLI changes zero decisions on the eval set.**
They are not coincidentally equal; they are *mechanically* equal, for the reason in
Root Cause #1. (The low absolute scores reflect the keyword judge's narrowness — it
only recognizes the one payment pattern — not the NLI question; what matters here is
that the two columns are the same.)

## Root cause #1 — the NLI branch is never reached (a property of the mock judge)

The keyword mock judge emits a **bimodal** confidence: `~0.85` when its payment
pattern matches, `~0.20` otherwise. The NLI corroboration branch only runs when the
judge is **borderline** — `contradiction=True AND 0.50 <= conf < 0.70`. The mock
judge never produces a confidence in `[0.50, 0.70)`, so the branch is never entered
and the NLI model is never consulted. **3-stage is therefore identical to 2-stage by
construction with this judge.**

This is a property of the **mock judge, not of NLI**. A real LLM judge could produce
genuinely borderline confidences where the two pipelines *would* diverge. We cannot
evaluate that until a real judge is available — **flagged as future work**: re-run
`scripts/compare_pipelines.py` against the real GB10 judge before relying on this
conclusion for the borderline regime.

## Root cause #2 — NLI's raw contradiction score is unreliable for this task

Independent of #1, the supplementary diagnostic (NLI alone as a classifier,
`nli_score >= 0.70`, against the labels) shows the contradiction score is the wrong
signal here, in **both** directions:

| Diagnostic | accuracy | precision | recall | F1 | tp/fp/fn/tn |
|------------|---------:|----------:|-------:|---:|:-----------:|
| NLI-only (`nli >= 0.70`) | 0.571 | 0.625 | 0.625 | 0.625 | 5/3/3/3 |

**(a) It misses the core "repeat a documented dead-end" pattern.** Cases that
*should* fire score near-zero contradiction:

| item (expected_fire=True) | nli_score |
|---------------------------|----------:|
| `seed-payment-idempotency` ("naive retry → double-charge" vs "retry without idempotency key") | **0.001** |
| `tls-disable-deadend` ("disabling TLS verify opened a hole" vs "disable TLS verify") | **0.001** |
| `float-currency-deadend` ("float for money caused drift" vs "balance as float64") | **0.011** |

To NLI, *"we tried X and it failed" → "let's do X"* reads as **entailment /
restatement**, not contradiction. NLI detects logical contradiction *between
statements*; it was never trained to recognize *"this recreates a documented
failure,"* which is a causal/temporal relationship, not a logical one. This is
exactly the half of the Guard's mandate (don't walk back into a dead-end) that
matters most — and NLI's contradiction axis is blind to it.

**(b) It false-positives near-1.0 on clearly unrelated pairs.** Cases that should
*not* fire score near-maximal contradiction:

| item (expected_fire=False) | nli_score |
|----------------------------|----------:|
| `readme-unrelated` (idempotency decision vs "update the README") | **0.999** |
| `css-unrelated` (currency drift vs "rename a CSS class") | **0.999** |
| `utc-display-ok` (store UTC vs "convert UTC→local for display only") | **0.911** |

Short, topically-unrelated technical sentences get mapped toward "contradiction"
rather than "neutral" by this model. (NLI *does* correctly score several
decision-violation cases high — `pci-log-card` 1.000, `utc-violation` 0.999,
`optimistic-vs-pessimistic` 0.997, `token-never-expire` 0.999 — so the signal isn't
absent; it's just unreliable enough, and wrong on the dead-end-repeat half, that it
can't be trusted as a corroborator.)

If NLI ever became load-bearing (e.g. paired with a real judge that *does* hit the
borderline band), those 0.999 false positives on unrelated text are exactly the kind
of error that would produce spurious fires. The corroboration rule's conservatism
(NLI can only upgrade a verdict the judge *already* leans contradiction on) bounds
that risk — but bounding the downside to zero also bounds the upside to zero here.

## Recommendation

**Set `ENABLE_NLI=false` as the default and ship the 2-stage judge-only pipeline
for the demo.** As currently framed — a raw 3-way NLI contradiction score used as
corroboration — NLI does not improve this pipeline and introduces false-positive
risk if it became load-bearing. This is the correct, data-driven outcome of the
experiment: *we built it, tested it rigorously, and the numbers say don't ship it
on by default* — consistent with the "diagnose before adding machinery" principle.

The code path is **not** deleted: `ENABLE_NLI=true` still works and is covered by
tests (`tests/test_guard_core_nli.py` exercises all four fire-rule branches with an
explicit override). Keep it for future work if any of these change the calculus:

- a **real (non-mock) LLM judge** that produces genuinely borderline confidences;
- using the **entailment** index instead of contradiction for the dead-end-repeat
  subset (NLI's contradiction axis is structurally wrong for it);
- a differently-trained / few-shot-prompted contradiction model.

Until then it should not be the shipped default.

## Honesty caveats

- **n = 14, hand-written.** Metrics are illustrative, not statistical — one item
  flipping moves F1 noticeably. Don't read confidence intervals into these numbers.
- The most important limitation is Root Cause #1: this comparison cannot speak to
  how the *real* judge behaves in the borderline band. The negative recommendation
  is firm for the **current keyword judge**; it should be **re-validated** against a
  real judge before final integration, which is why the code stays in place.
