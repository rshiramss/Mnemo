"""vLLM upstream forwarding plus per-turn orchestration (guard + capture).

Two response paths share the same shape:

  recall is done by the caller → forward augmented body to vLLM →
  accumulate assistant text → guard-check → optional warning append → capture.

Streaming relays chunks unbuffered as they arrive; vLLM's own `[DONE]` is
suppressed so we can emit a single terminator after any guard warning.
"""

import json
import logging
from collections.abc import AsyncIterator

import httpx

from app.config import Settings
from app.models.openai import SSE_DONE, ChatBody, Message
from app.services import sse
from app.services.capture import schedule_capture
from app.services.guard import check_guard
from app.services.messages import (
    append_warning_to_response,
    build_guard_warning,
    extract_delta_text,
    extract_message_text,
)

logger = logging.getLogger(__name__)

_FALLBACK_COMPLETION_ID = "chatcmpl-person-a"


def chat_completions_url(settings: Settings) -> str:
    return f"{settings.vllm_base_url.rstrip('/')}/chat/completions"


def models_url(settings: Settings, model_id: str | None = None) -> str:
    base = f"{settings.vllm_base_url.rstrip('/')}/models"
    return f"{base}/{model_id}" if model_id else base


def _vllm_timeout(settings: Settings) -> httpx.Timeout:
    # Bound connect; leave read/write/pool unbounded so long streams survive.
    return httpx.Timeout(None, connect=settings.vllm_connect_timeout_s)


async def stream_chat_completion(
    *,
    client: httpx.AsyncClient,
    settings: Settings,
    body: ChatBody,
    headers: dict[str, str],
    repo: str,
    original_messages: list[Message],
) -> AsyncIterator[bytes]:
    """Stream vLLM's SSE to the client, then guard-append and capture.

    Yields raw SSE bytes. Accumulates assistant text in parallel for the
    post-stream guard check; the relayed chunks themselves are untouched.
    """
    text_parts: list[str] = []
    model = str(body.get("model", ""))
    completion_id = _FALLBACK_COMPLETION_ID

    try:
        async with client.stream(
            "POST",
            chat_completions_url(settings),
            json=body,
            headers=headers,
            timeout=_vllm_timeout(settings),
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line:
                    continue
                payload = sse.parse_data_payload(line)
                if payload == SSE_DONE:
                    break  # suppress; emit our own terminator after guard
                if payload is not None:
                    chunk = _safe_json(payload)
                    if chunk is not None:
                        text_parts.append(extract_delta_text(chunk))
                        model = chunk.get("model") or model
                        completion_id = chunk.get("id") or completion_id
                yield (line + "\n\n").encode()
    except httpx.HTTPError as error:
        logger.error("vLLM stream failed repo=%s err=%s", repo, error)
        notice = f"[proxy error contacting model: {error}]"
        yield sse.encode_event(
            sse.build_warning_chunk(notice, model=model, completion_id=completion_id)
        )
        yield sse.DONE_EVENT
        return

    assistant_text = "".join(text_parts)
    guard = await check_guard(client, settings, repo, assistant_text)
    if guard and guard.fire:
        warning = build_guard_warning(guard.reason, guard.evidence)
        yield sse.encode_event(
            sse.build_warning_chunk(warning, model=model, completion_id=completion_id)
        )
        assistant_text += warning

    yield sse.DONE_EVENT
    schedule_capture(client, settings, repo, original_messages, assistant_text)


async def complete_chat(
    *,
    client: httpx.AsyncClient,
    settings: Settings,
    body: ChatBody,
    headers: dict[str, str],
    repo: str,
    original_messages: list[Message],
) -> ChatBody:
    """Non-streaming path: one upstream call, guard-append, capture, return JSON."""
    response = await client.post(
        chat_completions_url(settings),
        json=body,
        headers=headers,
        timeout=_vllm_timeout(settings),
    )
    response.raise_for_status()
    result: ChatBody = response.json()

    assistant_text = extract_message_text(result)
    guard = await check_guard(client, settings, repo, assistant_text)
    if guard and guard.fire:
        warning = build_guard_warning(guard.reason, guard.evidence)
        append_warning_to_response(result, warning)
        assistant_text += warning

    schedule_capture(client, settings, repo, original_messages, assistant_text)
    return result


def _safe_json(payload: str) -> ChatBody | None:
    try:
        return json.loads(payload)
    except json.JSONDecodeError:
        return None
