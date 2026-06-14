"""Person C /guard/check client. Decides whether to append a guard warning.

Fails open: if Person C is down we never block the user response (plan §Step 4),
so any failure degrades to "no warning".
"""

import logging
import time

import httpx

from app.config import Settings
from app.models.guard import GuardResult

logger = logging.getLogger(__name__)


async def check_guard(
    client: httpx.AsyncClient, settings: Settings, repo: str, response_text: str
) -> GuardResult | None:
    """Return the guard verdict for `response_text`, or None on empty/failure."""
    if not response_text:
        return None

    url = f"{settings.person_c_url.rstrip('/')}/guard/check"
    started = time.monotonic()
    try:
        response = await client.post(
            url,
            json={"repo": repo, "response": response_text},
            timeout=settings.guard_timeout_s,
        )
        response.raise_for_status()
        result = GuardResult.model_validate(response.json())
    except (httpx.HTTPError, ValueError) as error:
        logger.warning(
            "guard check failed repo=%s err=%s; skipping append", repo, error
        )
        return None

    elapsed_ms = (time.monotonic() - started) * 1000
    logger.info("guard ok repo=%s fire=%s ms=%.0f", repo, result.fire, elapsed_ms)
    return result
