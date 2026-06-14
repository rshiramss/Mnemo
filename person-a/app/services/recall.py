"""Person B /recall client. Fetches a repo-scoped memory block.

Fails open: recall must never block or break the user path (plan §Step 2), so a
slow or erroring Person B degrades to "no memory" rather than an error.
"""

import logging
import time

import httpx

from app.config import Settings
from app.models.recall import RecallResponse
from app.services.messages import format_memory_block

logger = logging.getLogger(__name__)


async def recall_memory(
    client: httpx.AsyncClient, settings: Settings, repo: str, query: str
) -> str:
    """Return a formatted memory block for `repo`/`query`, or "" on any failure."""
    if not query:
        return ""

    url = f"{settings.person_b_url.rstrip('/')}/recall"
    started = time.monotonic()
    try:
        response = await client.post(
            url,
            json={"repo": repo, "query": query},
            timeout=settings.recall_timeout_s,
        )
        response.raise_for_status()
        recalled = RecallResponse.model_validate(response.json())
    except (httpx.HTTPError, ValueError) as error:
        logger.warning(
            "recall failed repo=%s err=%s; forwarding without memory", repo, error
        )
        return ""

    elapsed_ms = (time.monotonic() - started) * 1000
    logger.info(
        "recall ok repo=%s chunks=%d ms=%.0f", repo, len(recalled.chunks), elapsed_ms
    )
    return format_memory_block(recalled.chunks)
