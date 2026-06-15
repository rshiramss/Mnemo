"""Runtime configuration, loaded from environment variables.

See README for the full table. Defaults target a single-host dev setup where
vLLM, Person B, and Person C all run on localhost.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Upstreams. vllm_base_url already includes the `/v1` suffix.
    #
    # Person B (memory-core) and Person C (guard) were merged into a single
    # service: the guard's /guard/check route lives inside memory-core and calls
    # the guard pipeline in-process. So both URLs default to the one memory-core
    # host (:8090). They stay as separate settings so the guard could be split
    # back out later without touching the recall/capture wiring.
    vllm_base_url: str = "http://127.0.0.1:8000/v1"
    person_b_url: str = "http://127.0.0.1:8090"
    person_c_url: str = "http://127.0.0.1:8090"

    # Per-hop timeouts (seconds). Recall and guard fail open so they never
    # block the user path for long; capture is fire-and-forget.
    recall_timeout_s: float = 3.0
    guard_timeout_s: float = 10.0
    capture_timeout_s: float = 10.0

    # Bound how long we wait to *connect* to vLLM; reads are unbounded so long
    # reasoning streams are not cut off (OpenShell allows up to 120s idle).
    vllm_connect_timeout_s: float = 10.0

    host: str = "0.0.0.0"
    port: int = 8100
    log_level: str = "info"

    # Scope/repo fallback. The repo normally travels on the X-Mnemo-Repo header,
    # but some OpenAI-compatible agents cannot set custom headers. When this is
    # set, requests without the header use it instead of being rejected. Empty
    # (default) keeps the strict 400 — no implicit scope leakage.
    default_repo: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
