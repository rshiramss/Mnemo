"""Central configuration for the Guard service.

Every tunable value lives here. No other module (outside the explicitly-labeled
mock servers) should hardcode these constants — they all read from this module,
which in turn reads from env vars with the team's documented defaults.
"""
import os


def _get_float(name: str, default: float) -> float:
    return float(os.environ.get(name, default))


def _get_int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


def _get_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


# --- Service dependencies (env-overridable) ---
# INTEGRATION: http://localhost:8090 -> replace with the real memory-core URL,
#              owner: Person B, reason: default points at the local mock server;
#              set MEMORY_URL env var to B's service at integration.
MEMORY_URL: str = os.environ.get("MEMORY_URL", "http://localhost:8090")
# INTEGRATION: http://localhost:8001/v1 -> replace with the GB10 vLLM OpenAI URL,
#              owner: GB10, reason: default points at the local mock judge; set
#              LOCAL_MODEL_URL env var to the real GB10 endpoint at integration.
LOCAL_MODEL_URL: str = os.environ.get("LOCAL_MODEL_URL", "http://localhost:8001/v1")

# --- Tuning constants (locked; env-overridable for ops only) ---
SIM_GATE: float = _get_float("SIM_GATE", 0.80)          # stage-1 similarity threshold
JUDGE_CONF_GATE: float = _get_float("JUDGE_CONF_GATE", 0.70)  # stage-2 confidence to fire
RATE_LIMIT_SECS: int = _get_int("RATE_LIMIT_SECS", 60)  # per-repo min seconds between fires

# Stage-1 chunk types to consider for contradiction detection.
# Overridable via comma-separated STAGE1_TYPES env var.
STAGE1_TYPES: list[str] = [
    t.strip()
    for t in os.environ.get("STAGE1_TYPES", "tried_and_failed,decision").split(",")
    if t.strip()
]

# Max matches to request from memory-core in stage 1.
MAX_MATCHES: int = _get_int("MAX_MATCHES", 8)

# --- NLI corroboration stage (Person C, additive between stage 1 and stage 2) ---
# Local cross-encoder NLI gives an independent contradiction signal that can
# corroborate a *lower-confidence* judge verdict. Pure kill-switch: with
# ENABLE_NLI=false the NLI client is never called and behavior is byte-identical
# to the original two-stage pipeline.
# INTEGRATION: False -> revisit once the REAL GB10 judge is wired, owner: Person A,
#              reason: validated negative result — see NLI_COMPARISON.md. NLI changes
#              zero decisions with the current (bimodal keyword) judge and the raw
#              contradiction score is unreliable for this task, so it ships OFF.
#              Set ENABLE_NLI=true to re-enable (code path stays tested) and re-run
#              scripts/compare_pipelines.py against a real continuous-confidence judge.
ENABLE_NLI: bool = _get_bool("ENABLE_NLI", False)           # fallback kill-switch
# INTEGRATION: cross-encoder/nli-deberta-v3-small -> confirm/replace, owner:
#              Person C, reason: if a different local NLI model is chosen, RE-RUN
#              the label-order verification in nli_client (CONTRADICTION_INDEX may
#              differ) before changing this.
NLI_MODEL_NAME: str = os.environ.get(
    "NLI_MODEL_NAME", "cross-encoder/nli-deberta-v3-small")
# NLI contradiction score needed to corroborate a borderline judge verdict.
NLI_CONTRADICTION_GATE: float = _get_float("NLI_CONTRADICTION_GATE", 0.70)
# Min judge confidence before NLI corroboration is even allowed to count.
JUDGE_CONF_FLOOR: float = _get_float("JUDGE_CONF_FLOOR", 0.50)
