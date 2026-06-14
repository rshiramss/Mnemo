"""Pure helpers for reading, transforming, and building chat messages.

No I/O here — just message/content logic. SSE wire framing lives in `sse.py`.
"""

from app.models.openai import ROLE_SYSTEM, ROLE_USER, ChatBody, Message


def extract_latest_user_text(messages: list[Message]) -> str:
    """Return the text of the most recent user turn, used as the recall query.

    Handles both string content and multimodal part lists (concatenating the
    text parts). Returns "" if there is no user message.
    """
    for message in reversed(messages):
        if message.get("role") == ROLE_USER:
            return _content_to_text(message.get("content"))
    return ""


def _content_to_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [
            part.get("text", "")
            for part in content
            if isinstance(part, dict) and part.get("type") == "text"
        ]
        return "\n".join(part for part in parts if part)
    return ""


def inject_memory(messages: list[Message], repo: str, memory_block: str) -> list[Message]:
    """Return a new messages list with one memory system message prepended.

    Placement rule: always prepend (plan §Step 2). The input list is not mutated.
    """
    system_message: Message = {
        "role": ROLE_SYSTEM,
        "content": f"Relevant memory for {repo}:\n\n{memory_block}",
    }
    return [system_message, *messages]


def extract_delta_text(chunk: ChatBody) -> str:
    """Pull assistant text from one streaming chat.completion.chunk.

    Includes `reasoning_content` when present so the guard and capture see the
    full model output (plan edge case 3). Used for accumulation only — the
    original chunk is relayed to the client untouched.
    """
    choices = chunk.get("choices") or []
    if not choices:
        return ""
    delta = choices[0].get("delta") or {}
    return _join_reasoning_and_content(
        delta.get("reasoning_content"), delta.get("content")
    )


def extract_message_text(response: ChatBody) -> str:
    """Pull assistant text from a non-streaming chat completion response."""
    choices = response.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    return _join_reasoning_and_content(
        message.get("reasoning_content"), message.get("content")
    )


def _join_reasoning_and_content(reasoning: object, content: object) -> str:
    text = ""
    if isinstance(reasoning, str):
        text += reasoning
    if isinstance(content, str):
        text += content
    return text


def append_warning_to_response(response: ChatBody, warning: str) -> None:
    """Append guard `warning` to the assistant content of an owned response dict.

    Mutates `response` in place — it is the locally-parsed, short-lived copy we
    are about to return to the client, not shared state.
    """
    choices = response.get("choices") or []
    if not choices:
        return
    message = choices[0].setdefault("message", {})
    existing = message.get("content")
    message["content"] = (existing if isinstance(existing, str) else "") + warning


def build_guard_warning(reason: str, evidence: list) -> str:
    """Format the guard banner appended after the model's answer.

    `evidence` is the list of supporting chunks from /guard/check; we surface
    each chunk's `content_snippet` as a bullet so the warning cites what prior
    memory it contradicts.
    """
    warning = f"\n\n---\n⚠ Guardrail: {reason}"
    snippets = [
        getattr(item, "content_snippet", "").strip()
        for item in evidence
        if getattr(item, "content_snippet", "").strip()
    ]
    if snippets:
        warning += "\nEvidence:"
        for snippet in snippets:
            warning += f"\n- {snippet}"
    warning += "\n---"
    return warning
