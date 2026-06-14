"""Contract for Person B's /recall endpoint.

memory-core does the formatting server-side (it groups chunks by type and tags
tried_and_failed dead-ends — see memory-core/recall.py), so /recall returns a
single ready-to-inject `block` string rather than raw chunks.
"""

from pydantic import BaseModel


class RecallResponse(BaseModel):
    block: str = ""
