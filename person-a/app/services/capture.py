"""Person B /capture client. Fire-and-forget recording of each turn.

The response path dispatches capture and moves on immediately (plan §Step 5);
it never waits for the result. Failures are logged, never surfaced.
"""

import asyncio
import logging

import httpx

from app.config import Settings
from app.models.capture import CaptureRequest
from app.models.openai import Message

logger = logging.getLogger(__name__)

# Hold references to in-flight tasks so they are not garbage-collected mid-flight.
_pending: set[asyncio.Task] = set()


def schedule_capture(
    client: httpx.AsyncClient,
    settings: Settings,
    repo: str,
    messages: list[Message],
    answer: str,
) -> None:
    """Dispatch a capture in the background and return immediately."""
    task = asyncio.create_task(_capture(client, settings, repo, messages, answer))
    _pending.add(task)
    task.add_done_callback(_pending.discard)


async def _capture(
    client: httpx.AsyncClient,
    settings: Settings,
    repo: str,
    messages: list[Message],
    answer: str,
) -> None:
    url = f"{settings.person_b_url.rstrip('/')}/capture"
    payload = CaptureRequest(repo=repo, messages=messages, answer=answer)
    try:
        response = await client.post(
            url, json=payload.model_dump(), timeout=settings.capture_timeout_s
        )
        response.raise_for_status()
    except httpx.HTTPError as error:
        logger.warning("capture failed repo=%s err=%s", repo, error)
