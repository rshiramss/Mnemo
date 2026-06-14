"""Server-Sent Events wire framing for the OpenAI streaming protocol.

Encodes/decodes `data: ...` lines and builds synthetic chat.completion.chunk
events (used to inject the guard warning into a live stream).
"""

import json
import time

from app.models.openai import SSE_DATA_PREFIX, SSE_DONE

DONE_EVENT = f"{SSE_DATA_PREFIX}{SSE_DONE}\n\n".encode()


def encode_event(payload: str) -> bytes:
    """Wrap a JSON payload string as one SSE `data:` event."""
    return f"{SSE_DATA_PREFIX}{payload}\n\n".encode()


def parse_data_payload(line: str) -> str | None:
    """Return the payload of a `data:` line (JSON or `[DONE]`), else None.

    Tolerates a missing space after the colon.
    """
    if line.startswith(SSE_DATA_PREFIX):
        return line[len(SSE_DATA_PREFIX) :].strip()
    if line.startswith("data:"):
        return line[len("data:") :].strip()
    return None


def build_warning_chunk(text: str, *, model: str, completion_id: str) -> str:
    """Serialize a chat.completion.chunk that emits `text` as an assistant delta."""
    chunk = {
        "id": completion_id,
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}],
    }
    return json.dumps(chunk)
