"""OpenAI-compatible routes that OpenClaw points at instead of raw vLLM.

  GET  /v1/models[/{id}]      -> proxied to vLLM (discovery)
  POST /v1/chat/completions   -> recall -> augment -> stream/complete -> guard -> capture
  POST /v1/embeddings         -> blind proxy to vLLM (no memory/guard)
"""

import json
import logging

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse

from app.config import Settings, get_settings
from app.services import vllm
from app.services.messages import extract_latest_user_text, inject_memory
from app.services.recall import recall_memory

logger = logging.getLogger(__name__)
router = APIRouter()

SSE_MEDIA_TYPE = "text/event-stream"


def _http_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.http_client


def _upstream_headers(request: Request) -> dict[str, str]:
    """Headers forwarded to vLLM. Keep auth; drop X-Mnemo-Repo and hop-by-hop.

    Person B/C receive the repo in the JSON body, not via this header upstream.
    """
    headers: dict[str, str] = {}
    authorization = request.headers.get("authorization")
    if authorization:
        headers["authorization"] = authorization
    return headers


@router.get("/v1/models")
async def list_models(
    request: Request, settings: Settings = Depends(get_settings)
) -> Response:
    return await _proxy_models(request, settings, model_id=None)


@router.get("/v1/models/{model_id}")
async def get_model(
    model_id: str, request: Request, settings: Settings = Depends(get_settings)
) -> Response:
    return await _proxy_models(request, settings, model_id=model_id)


async def _proxy_models(
    request: Request, settings: Settings, model_id: str | None
) -> Response:
    client = _http_client(request)
    try:
        upstream = await client.get(
            vllm.models_url(settings, model_id),
            headers=_upstream_headers(request),
            timeout=settings.guard_timeout_s,
        )
    except httpx.HTTPError as error:
        raise HTTPException(status_code=502, detail=f"vLLM unavailable: {error}")
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        media_type=upstream.headers.get("content-type", "application/json"),
    )


@router.post("/v1/chat/completions")
async def chat_completions(
    request: Request,
    x_mnemo_repo: str | None = Header(default=None, alias="X-Mnemo-Repo"),
    settings: Settings = Depends(get_settings),
):
    repo = x_mnemo_repo or settings.default_repo
    if not repo:
        raise HTTPException(status_code=400, detail="Missing X-Mnemo-Repo header")

    body = await _parse_chat_body(request)
    original_messages: list = body["messages"]
    client = _http_client(request)

    # Step 2 — recall (fails open to empty) and inject as a system message.
    query = extract_latest_user_text(original_messages)
    memory_block = await recall_memory(client, settings, repo, query)
    messages = (
        inject_memory(original_messages, repo, memory_block)
        if memory_block
        else original_messages
    )
    outbound = {**body, "messages": messages}
    headers = _upstream_headers(request)

    # Step 3–5 — forward, stream/complete, guard-append, capture.
    if bool(body.get("stream", False)):
        generator = vllm.stream_chat_completion(
            client=client,
            settings=settings,
            body=outbound,
            headers=headers,
            repo=repo,
            original_messages=original_messages,
        )
        return StreamingResponse(generator, media_type=SSE_MEDIA_TYPE)

    try:
        result = await vllm.complete_chat(
            client=client,
            settings=settings,
            body=outbound,
            headers=headers,
            repo=repo,
            original_messages=original_messages,
        )
    except httpx.HTTPStatusError as error:
        return JSONResponse(
            status_code=error.response.status_code, content=_error_body(error.response)
        )
    except httpx.HTTPError as error:
        raise HTTPException(status_code=502, detail=f"vLLM error: {error}")
    return JSONResponse(content=result)


@router.post("/v1/embeddings")
async def embeddings(
    request: Request, settings: Settings = Depends(get_settings)
) -> Response:
    """Blind passthrough — embeddings need no memory or guard."""
    client = _http_client(request)
    url = f"{settings.vllm_base_url.rstrip('/')}/embeddings"
    try:
        upstream = await client.post(
            url,
            content=await request.body(),
            headers={**_upstream_headers(request), "content-type": "application/json"},
            timeout=settings.guard_timeout_s,
        )
    except httpx.HTTPError as error:
        raise HTTPException(status_code=502, detail=f"vLLM error: {error}")
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        media_type=upstream.headers.get("content-type", "application/json"),
    )


async def _parse_chat_body(request: Request) -> dict:
    try:
        body = await request.json()
    except (json.JSONDecodeError, ValueError):
        raise HTTPException(status_code=400, detail="Request body must be valid JSON")
    if not isinstance(body, dict) or not isinstance(body.get("messages"), list):
        raise HTTPException(
            status_code=400, detail="Body must contain a 'messages' array"
        )
    return body


def _error_body(response: httpx.Response) -> dict:
    try:
        return response.json()
    except ValueError:
        return {"error": {"message": response.text}}
