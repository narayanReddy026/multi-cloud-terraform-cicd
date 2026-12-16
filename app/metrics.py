"""Prometheus metrics for the inference service.

Exposed on ``/metrics`` and scraped by Prometheus (see
``monitoring/prometheus.yml``). The Grafana dashboard in
``monitoring/grafana/dashboards/`` visualises exactly these series.
"""

from prometheus_client import Counter, Gauge, Histogram

REQUEST_COUNT = Counter(
    "llm_requests_total",
    "Total HTTP requests handled, by endpoint and status code.",
    labelnames=("endpoint", "status"),
)

REQUEST_LATENCY = Histogram(
    "llm_request_latency_seconds",
    "End-to-end request latency in seconds, by endpoint.",
    labelnames=("endpoint",),
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

TOKENS_GENERATED = Counter(
    "llm_tokens_generated_total",
    "Total output tokens produced by the model.",
)

PROMPT_TOKENS = Counter(
    "llm_prompt_tokens_total",
    "Total input (prompt) tokens processed by the model.",
)

ERROR_COUNT = Counter(
    "llm_errors_total",
    "Total errors raised while serving requests, by endpoint and error type.",
    labelnames=("endpoint", "error_type"),
)

MODEL_LOAD_TIME = Gauge(
    "llm_model_load_time_seconds",
    "Time taken to load the model at startup, in seconds.",
)

MODEL_INFO = Gauge(
    "llm_model_info",
    "Static model metadata; value is always 1, details are in the labels.",
    labelnames=("model_name", "mode"),
)
