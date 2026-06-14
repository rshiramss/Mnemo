"""Contract for Person C's /guard/check endpoint."""

from pydantic import BaseModel


class GuardResult(BaseModel):
    fire: bool = False
    reason: str = ""
    evidence: str = ""
