"""Mnemo memory-core configuration. All frozen params live here, baked from cntxt."""
import os

# --- server ---
MEMORY_HOST = os.getenv("MEMORY_HOST", "0.0.0.0")
MEMORY_PORT = int(os.getenv("MEMORY_PORT", "8090"))

# --- storage ---
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://mnemo:mnemo@localhost:5432/mnemo",
)

# --- local models (all OpenAI-compatible, served by vLLM on the GB10) ---
# Embeddings endpoint (POST {EMBED_BASE_URL}/embeddings). If unset, we fall back
# to a deterministic local hash embedding so /embed + /find_similar work end-to-end
# with zero model dependency (fail-open dev path).
EMBED_BASE_URL = os.getenv("EMBED_BASE_URL", "").rstrip("/")
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")
EMBED_DIM = int(os.getenv("EMBED_DIM", "384"))   # matches the served embedder (all-MiniLM-L6-v2 = 384); must equal schema.sql vector(N)

# Chat/extraction model (POST {LOCAL_MODEL_URL}/chat/completions). If unset,
# /capture degrades to a no-op 200 (fire-and-forget contract still honored).
LOCAL_MODEL_URL = os.getenv("LOCAL_MODEL_URL", "").rstrip("/")
LOCAL_MODEL = os.getenv("LOCAL_MODEL", "local-model")

# --- frozen retrieval params (do NOT re-tune) ---
RRF_K = 60
RECALL_TOP_K = 8
MIN_VECTOR_SIM = 0.20            # only applied when no chunk_type filter (i.e. recall)

# --- frozen dedup params (session-aware) ---
DEDUP_WITHIN_SESSION = 0.95
DEDUP_CROSS_SESSION = 0.97

# --- capture batching ---
CAPTURE_BATCH_MESSAGES = 10     # cntxt: every 10 messages or 5 minutes


# =============================================================================
# Guard pipeline tunables (Person C — merged in from the standalone guard config)
# =============================================================================
# These were the constants in the standalone guard service's config.py. They are
# merged here ADDITIVELY: every value below is new — none collides with a Person B
# frozen param above. The ONE name that already existed is LOCAL_MODEL_URL, and we
# deliberately did NOT redefine it: B's definition (default "" => fail-open, judge
# disabled) is the source of truth, and the guard's JudgeClient reads that same
# value. See REPORT.md / INTEGRATION.md for the locked guard decisions.


def _get_float(name: str, default: float) -> float:
    return float(os.environ.get(name, default))


def _get_int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


def _get_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


# --- guard service deps ---
# INTEGRATION: MEMORY_URL is only used by the STANDALONE guard deployment
#              (memory_client.py / guard_app.py). In the MERGED memory-core
#              service the guard calls embeddings.embed + db.find_similar
#              IN-PROCESS (see memory_adapter.py), so MEMORY_URL is unused on
#              the /guard/check path. Kept for the standalone client + dev.
MEMORY_URL: str = os.environ.get("MEMORY_URL", "http://localhost:8090")
# NOTE: LOCAL_MODEL_URL is defined above (B's frozen param). The guard's
#       JudgeClient reads config.LOCAL_MODEL_URL — unset => no judge wired
#       (fail-open: /guard/check returns no-fire). For the GB10 demo, set
#       LOCAL_MODEL_URL to the real vLLM OpenAI-compatible endpoint.

# --- guard tuning constants (LOCKED; env-overridable for ops only) ---
SIM_GATE: float = _get_float("SIM_GATE", 0.80)                 # stage-1 similarity threshold
JUDGE_CONF_GATE: float = _get_float("JUDGE_CONF_GATE", 0.70)   # stage-2 confidence to fire
RATE_LIMIT_SECS: int = _get_int("RATE_LIMIT_SECS", 60)         # per-repo min seconds between fires

# Stage-1 chunk types considered for contradiction detection (comma-separated env override).
STAGE1_TYPES: list[str] = [
    t.strip()
    for t in os.environ.get("STAGE1_TYPES", "tried_and_failed,decision").split(",")
    if t.strip()
]

# Max matches to request from memory-core in stage 1.
MAX_MATCHES: int = _get_int("MAX_MATCHES", 8)

# --- NLI corroboration stage (additive between stage 1 and stage 2) ---
# Pure kill-switch: ENABLE_NLI=false => NLI client never built/called and behavior
# is byte-identical to the original two-stage pipeline. Ships OFF (validated
# negative result — see NLI_COMPARISON.md). Set ENABLE_NLI=true to re-enable the
# (already-tested) code path and re-run scripts/compare_pipelines.py against a real
# continuous-confidence judge.
ENABLE_NLI: bool = _get_bool("ENABLE_NLI", False)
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
