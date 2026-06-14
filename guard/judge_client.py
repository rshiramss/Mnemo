"""Async client for the local LLM judge (LOCAL_MODEL_URL, OpenAI-compatible).

Calls POST {LOCAL_MODEL_URL}/chat/completions at temperature 0 with a prompt
that includes the candidate text and the matched chunk content, asking the model
to return ONLY:
  {"contradiction": bool, "confidence": float, "reason": str}

Output parsing is defensive: the model may wrap the JSON in markdown fences or
add surrounding prose.
"""
from __future__ import annotations

import json
import re

import httpx

from guard import config

_SYSTEM_PROMPT = (
    "You are a strict contradiction detector for a coding agent's memory. "
    "You are given a CANDIDATE action/plan the agent is about to take, and a "
    "PRIOR memory chunk (a past decision or a previously-tried-and-failed "
    "approach) from the same repository. Decide whether the candidate "
    "contradicts, repeats, or walks back into the dead-end described by the "
    "prior chunk. "
    'Respond with ONLY a JSON object of the exact form '
    '{"contradiction": bool, "confidence": float, "reason": str}. '
    "confidence is your 0.0-1.0 certainty that a real contradiction/dead-end "
    "exists. Do not include any other text."
)

_USER_TEMPLATE = (
    "PRIOR MEMORY CHUNK ({chunk_type}):\n{chunk_content}\n\n"
    "CANDIDATE (what the agent is about to do):\n{candidate}\n\n"
    "Does the candidate contradict or repeat the dead-end of the prior chunk? "
    "Return only the JSON object."
)


class JudgeClient:
    # INTEGRATION: model="local" -> replace with the served GB10 model id,
    #              owner: GB10, reason: placeholder sent as the OpenAI
    #              `model` field; the real vLLM expects its actual served model name.
    def __init__(self, base_url: str | None = None, model: str = "local",
                 timeout: float = 60.0):
        self.base_url = (base_url or config.LOCAL_MODEL_URL).rstrip("/")
        self.model = model
        self.timeout = timeout

    async def judge(self, candidate: str, chunk_content: str,
                    chunk_type: str = "") -> dict:
        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": _USER_TEMPLATE.format(
                chunk_type=chunk_type or "memory",
                chunk_content=chunk_content,
                candidate=candidate,
            )},
        ]
        payload = {"model": self.model, "messages": messages, "temperature": 0}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/chat/completions", json=payload)
            resp.raise_for_status()
            data = resp.json()
        content = data["choices"][0]["message"]["content"]
        return self._parse(content)

    @staticmethod
    def _parse(content: str) -> dict:
        """Extract the judge JSON from possibly-messy model output."""
        raw = _extract_json(content)
        obj = json.loads(raw)
        return {
            "contradiction": bool(obj.get("contradiction", False)),
            "confidence": float(obj.get("confidence", 0.0)),
            "reason": str(obj.get("reason", "")),
        }


def _extract_json(content: str) -> str:
    text = content.strip()
    # Strip ```json ... ``` or ``` ... ``` fences if present.
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    # Fall back to the first {...} balanced-ish object.
    if not text.startswith("{"):
        brace = re.search(r"\{.*\}", text, re.DOTALL)
        if brace:
            text = brace.group(0)
    return text
