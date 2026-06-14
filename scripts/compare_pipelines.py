"""Step 7: compare the shipped 2-stage pipeline vs the new 3-stage (judge + NLI).

WHAT THIS USES (state it plainly so the comparison is interpretable):
  * Stage 1 (similarity): the eval pairs in tests/fixtures/nli_eval_set.json are
    hand-curated to be topically related, so stage 1 is NOT what we're testing.
    We report each pair's mock concept-embedding similarity for transparency but
    treat every eval pair as a stage-1 SURVIVOR (the existing concept map only
    covers the payment demo vocabulary, so gating on it here would just drop most
    items for reasons unrelated to the judge-vs-judge+NLI question).
  * Stage 2 (judge): the EXISTING keyword mock judge (mock_judge_server._decide),
    fed the same chunk+candidate prompt the real JudgeClient builds. Deterministic
    baseline — the whole point is whether REAL local NLI adds signal on top of the
    judge we actually have.
  * NLI: the REAL cross-encoder model (cross-encoder/nli-deberta-v3-small),
    loaded from the local HF cache.

Two decisions per item:
  2-stage (shipped):  fire = contradiction AND judge_conf >= JUDGE_CONF_GATE
  3-stage (new rule): fire = (contradiction AND judge_conf >= JUDGE_CONF_GATE)
                          OR (contradiction AND judge_conf >= JUDGE_CONF_FLOOR
                              AND nli >= NLI_CONTRADICTION_GATE)

Run:  HF_HUB_OFFLINE=1 python scripts/compare_pipelines.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import mock_judge_server as mock_judge
from guard import config
from guard.nli_client import CONTRADICTION_INDEX, _softmax
from mock_memory_server import cosine, fake_embedding

EVAL_PATH = ROOT / "tests" / "fixtures" / "nli_eval_set.json"


def _judge(chunk_content: str, candidate_text: str) -> dict:
    # Mirror the JudgeClient prompt shape (chunk first, then candidate) so the
    # keyword mock keys on the same text the real path would send.
    prompt = f"PRIOR MEMORY CHUNK:\n{chunk_content}\n\nCANDIDATE:\n{candidate_text}"
    return mock_judge._decide(prompt)


def _nli_scores(model, items) -> list[float]:
    pairs = [(it["chunk_content"], it["candidate_text"]) for it in items]
    out = []
    for p in pairs:
        logits = model.predict([p])[0]
        out.append(_softmax([float(x) for x in logits])[CONTRADICTION_INDEX])
    return out


def _two_stage(contra: bool, conf: float) -> bool:
    return contra and conf >= config.JUDGE_CONF_GATE


def _three_stage(contra: bool, conf: float, nli: float) -> bool:
    if contra and conf >= config.JUDGE_CONF_GATE:
        return True
    if (contra and conf >= config.JUDGE_CONF_FLOOR
            and nli >= config.NLI_CONTRADICTION_GATE):
        return True
    return False


def _metrics(preds: list[bool], gold: list[bool]) -> dict:
    tp = sum(1 for p, g in zip(preds, gold) if p and g)
    fp = sum(1 for p, g in zip(preds, gold) if p and not g)
    fn = sum(1 for p, g in zip(preds, gold) if not p and g)
    tn = sum(1 for p, g in zip(preds, gold) if not p and not g)
    n = len(gold)
    acc = (tp + tn) / n if n else 0.0
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "accuracy": acc, "precision": prec, "recall": rec, "f1": f1}


def _fmt_metrics(name: str, m: dict) -> str:
    return (f"{name:18} acc={m['accuracy']:.3f}  prec={m['precision']:.3f}  "
            f"rec={m['recall']:.3f}  f1={m['f1']:.3f}  "
            f"(tp={m['tp']} fp={m['fp']} fn={m['fn']} tn={m['tn']})")


def main() -> int:
    items = json.loads(EVAL_PATH.read_text())
    print("Loading REAL NLI model (cross-encoder/nli-deberta-v3-small) ...")
    from sentence_transformers import CrossEncoder
    model = CrossEncoder(config.NLI_MODEL_NAME)
    nli_scores = _nli_scores(model, items)

    print(f"\nConfig: JUDGE_CONF_GATE={config.JUDGE_CONF_GATE} "
          f"JUDGE_CONF_FLOOR={config.JUDGE_CONF_FLOOR} "
          f"NLI_CONTRADICTION_GATE={config.NLI_CONTRADICTION_GATE}")
    print("Judge = keyword mock (deterministic). NLI = real local cross-encoder.")
    print("Stage 1 neutralized: all curated eval pairs treated as survivors.\n")

    gold, p2, p3 = [], [], []
    rows = []
    changed = []
    for it, nli in zip(items, nli_scores):
        sim = cosine(fake_embedding(it["candidate_text"]),
                     fake_embedding(it["chunk_content"]))
        v = _judge(it["chunk_content"], it["candidate_text"])
        contra, conf = v["contradiction"], v["confidence"]
        d2 = _two_stage(contra, conf)
        d3 = _three_stage(contra, conf, nli)
        gold.append(it["expected_fire"])
        p2.append(d2)
        p3.append(d3)
        rows.append((it["id"], it["expected_fire"], sim, contra, conf, nli, d2, d3))
        if d2 != d3:
            changed.append(it["id"])

    # Per-item table.
    hdr = (f"{'id':32} {'exp':3} {'sim':5} {'jC':2} {'conf':4} "
           f"{'nli':5} {'2st':3} {'3st':4} delta")
    print(hdr)
    print("-" * len(hdr))
    for (cid, exp, sim, contra, conf, nli, d2, d3) in rows:
        delta = "<-- changed" if d2 != d3 else ""
        mark2 = "OK" if d2 == exp else "XX"
        mark3 = "OK" if d3 == exp else "XX"
        print(f"{cid:32} {str(exp)[0]:3} {sim:.2f}  {str(contra)[0]:2} "
              f"{conf:.2f} {nli:.3f} {str(d2)[0]}/{mark2} {str(d3)[0]}/{mark3} {delta}")

    m2 = _metrics(p2, gold)
    m3 = _metrics(p3, gold)
    print("\n=== PIPELINE METRICS (vs expected_fire) ===")
    print(_fmt_metrics("2-stage (shipped)", m2))
    print(_fmt_metrics("3-stage (judge+NLI)", m3))

    print(f"\nItems where 3-stage differs from 2-stage: "
          f"{len(changed)} ({changed if changed else 'none'})")
    if not changed:
        print("  -> The keyword judge's confidence is bimodal (0.85 / 0.20) and "
              "never lands in\n     the borderline [FLOOR, GATE) band, so the NLI "
              "corroboration clause is\n     never triggered. 3-stage == 2-stage "
              "on this eval set, by construction.")

    # Supplementary: NLI's intrinsic signal as a standalone classifier, to inform
    # whether NLI WOULD help if paired with a continuous-confidence (real) judge.
    nli_pred = [s >= config.NLI_CONTRADICTION_GATE for s in nli_scores]
    mn = _metrics(nli_pred, gold)
    print("\n=== SUPPLEMENTARY: NLI alone as a classifier (nli >= "
          f"{config.NLI_CONTRADICTION_GATE}) ===")
    print("(NOT how the pipeline uses it — diagnostic of NLI's intrinsic signal.)")
    print(_fmt_metrics("NLI-only", mn))
    nli_fp = [items[i]["id"] for i in range(len(items))
              if nli_pred[i] and not gold[i]]
    nli_fn = [items[i]["id"] for i in range(len(items))
              if not nli_pred[i] and gold[i]]
    print(f"NLI false positives (flags non-contradiction): {nli_fp}")
    print(f"NLI false negatives (misses contradiction):    {nli_fn}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
