"""One-off: download the NLI CrossEncoder into the local HuggingFace cache.

Run ONCE while online (we have internet during the build). After this, the model
loads from cache with HF_HUB_OFFLINE=1 — the "unplugged cable" demo condition.

    python scripts/prefetch_nli_model.py

Then validate offline:

    HF_HUB_OFFLINE=1 python scripts/prefetch_nli_model.py --offline-check
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sentence_transformers import CrossEncoder

from guard import config


def main() -> int:
    offline_check = "--offline-check" in sys.argv
    label = "OFFLINE-CHECK" if offline_check else "PREFETCH"
    print(f"[{label}] loading CrossEncoder({config.NLI_MODEL_NAME}) ...")
    model = CrossEncoder(config.NLI_MODEL_NAME)
    # Touch the model with a trivial pair so weights are actually realized.
    scores = model.predict([("A cat sits on the mat.", "A cat is on the mat.")])
    print(f"[{label}] loaded OK; sample raw scores: {scores}")
    if offline_check:
        print("[OFFLINE-CHECK] model loaded from cache with no network — PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
