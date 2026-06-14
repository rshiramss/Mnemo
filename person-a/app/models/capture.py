"""Contract for Person B's /capture endpoint (fire-and-forget).

Carries the *original* (pre-recall) messages plus the model's final answer so
memory reflects the true conversation.
"""

from pydantic import BaseModel

from app.models.openai import Message


class CaptureRequest(BaseModel):
    repo: str
    messages: list[Message]
    answer: str
