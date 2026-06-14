"""Minimal types and constants for the OpenAI chat-completions surface.

Person A forwards request and response bodies largely intact, so we model only
what it actually reads or builds — not the full OpenAI schema. Keeping the body
as a plain dict preserves unknown fields (tools, stream_options,
chat_template_kwargs, ...) on the way to vLLM.
"""

# A single chat message. `content` may be a string or a multimodal part list.
Message = dict[str, object]

# A chat-completions request/response body.
ChatBody = dict[str, object]

ROLE_SYSTEM = "system"
ROLE_USER = "user"
ROLE_ASSISTANT = "assistant"

# Server-Sent Events framing used by the OpenAI streaming protocol.
SSE_DATA_PREFIX = "data: "
SSE_DONE = "[DONE]"
