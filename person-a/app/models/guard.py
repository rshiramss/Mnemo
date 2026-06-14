"""Contract for the merged memory-core /guard/check endpoint (Person C pipeline).

The guard returns `evidence` as a list of supporting chunks (see
memory-core/INTEGRATION.md), not a string. Each item is the firing/near-miss
chunk with a `content_snippet` we surface in the warning banner. We keep the
model permissive (extra keys ignored) so guard-side additions don't break the
proxy.
"""

from pydantic import BaseModel, ConfigDict


class GuardEvidence(BaseModel):
    model_config = ConfigDict(extra="ignore")

    chunk_id: str | None = None
    chunk_type: str | None = None
    content_snippet: str = ""
    similarity: float | None = None
    judge_confidence: float | None = None
    judge_reason: str | None = None


class GuardResult(BaseModel):
    fire: bool = False
    reason: str = ""
    evidence: list[GuardEvidence] = []
