"""FastAPI application entry point.

Owns a single shared httpx.AsyncClient for the process lifetime (connection
pooling across vLLM, Person B, and Person C) and wires up the proxy routes.
"""

import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from app.config import get_settings
from app.routers import openai_proxy


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    _configure_logging(settings.log_level)
    app.state.http_client = httpx.AsyncClient()
    logger = logging.getLogger(__name__)
    logger.info(
        "Person A up: vllm=%s person_b=%s person_c=%s",
        settings.vllm_base_url,
        settings.person_b_url,
        settings.person_c_url,
    )
    try:
        yield
    finally:
        await app.state.http_client.aclose()


app = FastAPI(title="Person A — Mnemo Inference Proxy", lifespan=lifespan)
app.include_router(openai_proxy.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
