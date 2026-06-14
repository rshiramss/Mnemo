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
EMBED_DIM = int(os.getenv("EMBED_DIM", "1536"))  # FROZEN: 1536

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
