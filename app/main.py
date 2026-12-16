"""FastAPI inference service with first-class observability.

Endpoints:
    GET  /health    liveness + model metadata
    POST /generate  text generation (mock or Hugging Face backend)
    GET  /metrics   Prometheus exposition format

Every request is timed, counted, and logged as structured JSON with a
request ID, so latency/throughput/error behaviour is visible in
Prometheus + Grafana from the first minute the service runs.
"""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from app import metrics
from app.config import settings
from app.logging_config import configure_logging
from app.model import load_model

configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    model, load_time = load_model(settings.model_mode, settings.model_name)
    app.state.model = model
    metrics.MODEL_LOAD_TIME.set(load_time)
    metrics.MODEL_INFO.labels(model_name=model.name, mode=model.mode).set(1)
    yield


app = FastAPI(
    title="LLM Observability Stack",
    description="LLM inference service with Prometheus metrics and Grafana dashboards.",
    version="1.0.0",
    lifespan=lifespan,
)


class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=8192, examples=["Explain Kubernetes HPA in one sentence."])
    max_new_tokens: int | None = Field(default=None, ge=1, le=1024)


class GenerateResponse(BaseModel):
    text: str
    model: str
    mode: str
    prompt_tokens: int
    completion_tokens: int
    latency_seconds: float


@app.middleware("http")
async def observe(request: Request, call_next):
    """Time, count, and log every request; count unhandled errors."""
    request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
    endpoint = request.url.path
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:
        metrics.ERROR_COUNT.labels(endpoint=endpoint, error_type=type(exc).__name__).inc()
        metrics.REQUEST_COUNT.labels(endpoint=endpoint, status="500").inc()
        logger.exception(
            "Unhandled error",
            extra={"request_id": request_id, "endpoint": endpoint, "status": 500},
        )
        return JSONResponse(status_code=500, content={"detail": "internal server error"})
    latency = time.perf_counter() - start
    metrics.REQUEST_COUNT.labels(endpoint=endpoint, status=str(response.status_code)).inc()
    metrics.REQUEST_LATENCY.labels(endpoint=endpoint).observe(latency)
    response.headers["x-request-id"] = request_id
    logger.info(
        "request completed",
        extra={
            "request_id": request_id,
            "endpoint": endpoint,
            "status": response.status_code,
            "latency_seconds": round(latency, 4),
        },
    )
    return response


@app.get("/health")
async def health(request: Request) -> dict:
    model = request.app.state.model
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.environment,
        "model": model.name,
        "mode": model.mode,
    }


@app.post("/generate", response_model=GenerateResponse)
async def generate(payload: GenerateRequest, request: Request) -> GenerateResponse:
    model = request.app.state.model
    max_tokens = payload.max_new_tokens or settings.max_new_tokens
    result = model.generate(payload.prompt, max_tokens)
    metrics.TOKENS_GENERATED.inc(result.completion_tokens)
    metrics.PROMPT_TOKENS.inc(result.prompt_tokens)
    return GenerateResponse(
        text=result.text,
        model=model.name,
        mode=model.mode,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        latency_seconds=round(result.latency_seconds, 4),
    )


@app.get("/metrics")
async def prometheus_metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.host, port=settings.port)
