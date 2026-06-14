"""Contract for Person B's /recall endpoint."""

from pydantic import BaseModel


class RecallChunk(BaseModel):
    text: str
    score: float | None = None
    source: str | None = None


class RecallResponse(BaseModel):
    chunks: list[RecallChunk] = []
