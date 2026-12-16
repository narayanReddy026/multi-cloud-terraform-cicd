# Multi-Cloud Terraform CI/CD — LLM Observability Stack

![CI](https://github.com/narayanReddy026/multi-cloud-terraform-cicd/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688)
![License](https://img.shields.io/badge/license-MIT-green)

An LLM inference service built the way I'd run one in production: a FastAPI
API with Prometheus metrics and structured JSON logging from day one, a
pre-provisioned Grafana dashboard, Kubernetes manifests with autoscaling,
Terraform for the AWS/EKS platform underneath, and CI that lints, tests, and
smoke-tests the container on every push.

It runs anywhere with zero setup — the default **mock mode** needs no GPU, no
model downloads, and no API keys — and switches to a real Hugging Face model
with one environment variable.

## Architecture

```mermaid
flowchart LR
    client[Client] -->|POST /generate| api[FastAPI inference API]
    api --> model{Model backend}
    model -->|MODEL_MODE=mock| mock[Mock generator]
    model -->|MODEL_MODE=huggingface| hf[Hugging Face transformers]
    api -->|GET /metrics| prom[Prometheus]
    prom --> grafana[Grafana dashboard]
    api -->|structured JSON logs| logs[Log aggregator]
```

Request flow: every call is timed, counted, and logged with a request ID.
Prometheus scrapes `/metrics` every 15s; Grafana visualises latency
percentiles, throughput, token volume, and error rate.

## Tech stack

| Layer | Technology |
|---|---|
| API | Python 3.12, FastAPI, Pydantic, Uvicorn |
| Model serving | Hugging Face `transformers` (optional), deterministic mock backend |
| Metrics | Prometheus (`prometheus-client`), Grafana (provisioned dashboard) |
| Logging | Structured JSON to stdout |
| Containers | Docker (multi-stage, non-root), Docker Compose |
| Orchestration | Kubernetes (Deployment, Service, HPA, ConfigMap, Kustomize) |
| Infrastructure | Terraform modules — AWS VPC + EKS + managed node group |
| CI | GitHub Actions — ruff, pytest, Docker build + smoke test, `terraform validate` |

## Quickstart

```bash
git clone https://github.com/narayanReddy026/multi-cloud-terraform-cicd.git
cd multi-cloud-terraform-cicd
docker compose up --build
```

| Service | URL |
|---|---|
| Inference API | http://localhost:8000/health |
| API docs (OpenAPI) | http://localhost:8000/docs |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 (`admin` / `admin`, dashboard pre-loaded) |

### Try the API

```bash
# Health
curl http://localhost:8000/health

# Generate text (mock mode by default)
curl -X POST http://localhost:8000/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Explain Kubernetes HPA in one sentence.", "max_new_tokens": 64}'

# Prometheus metrics
curl http://localhost:8000/metrics | grep llm_
```

Generate a few requests, then open Grafana — the **LLM Observability Stack**
dashboard shows request latency (p50/p95/p99), throughput, tokens/sec, error
rate, and model load time.

### Run a real model

```bash
pip install -r requirements-ml.txt
MODEL_MODE=huggingface MODEL_NAME=distilgpt2 uvicorn app.main:app --port 8000
```

`MODEL_NAME` accepts any causal LM on the Hugging Face Hub. If the model
fails to load, the service logs the error and falls back to mock mode rather
than crash-looping.

### Run locally without Docker

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
pytest -v        # test suite (mock mode, no downloads)
ruff check app tests
```

## Metrics reference

| Metric | Type | Labels | Meaning |
|---|---|---|---|
| `llm_requests_total` | Counter | `endpoint`, `status` | Requests handled |
| `llm_request_latency_seconds` | Histogram | `endpoint` | End-to-end latency |
| `llm_tokens_generated_total` | Counter | — | Completion tokens produced |
| `llm_prompt_tokens_total` | Counter | — | Prompt tokens processed |
| `llm_errors_total` | Counter | `endpoint`, `error_type` | Unhandled errors |
| `llm_model_load_time_seconds` | Gauge | — | Startup model load time |
| `llm_model_info` | Gauge | `model_name`, `mode` | Active model metadata |

## Configuration

All configuration is via environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `MODEL_MODE` | `mock` | `mock` or `huggingface` |
| `MODEL_NAME` | `distilgpt2` | Hugging Face model ID |
| `MAX_NEW_TOKENS` | `128` | Default generation length |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `ENVIRONMENT` | `local` | Environment label in logs/health |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | Bind address |

## Deploy to Kubernetes

```bash
docker build -t multi-cloud-terraform-cicd:latest .
# Push to your registry and update the image in k8s/deployment.yaml, then:
kubectl apply -k k8s/
kubectl rollout status deployment/llm-api
kubectl port-forward svc/llm-api 8080:80
curl http://localhost:8080/health
```

The manifests include resource requests/limits, readiness and liveness
probes, a non-root security context, Prometheus scrape annotations, and an
HPA scaling 2–10 replicas on CPU/memory.

## Provision AWS infrastructure (Terraform)

Creates a VPC (public/private subnets across two AZs, NAT gateway) and an
EKS cluster with a managed node group:

```bash
cd terraform/aws
terraform init
terraform plan
terraform apply
aws eks update-kubeconfig --name llm-observability --region us-east-1
kubectl apply -k ../../k8s/
```

Defaults are sized for a small dev cluster (`t3.medium` nodes, 1–4 nodes);
override via `-var` flags or a `terraform.tfvars` file. An S3 backend block
is included (commented) for team use.

## Project structure

```
.
├── app/
│   ├── main.py            # FastAPI app, middleware, endpoints
│   ├── model.py           # Mock + Hugging Face backends
│   ├── metrics.py         # Prometheus metric definitions
│   ├── config.py          # Environment-based settings
│   └── logging_config.py  # Structured JSON logging
├── tests/                 # pytest suite (mock mode)
├── monitoring/
│   ├── prometheus.yml
│   └── grafana/           # Datasource + dashboard provisioning
├── k8s/                   # Deployment, Service, HPA, ConfigMap, Kustomize
├── terraform/aws/         # VPC + EKS modules
├── .github/workflows/     # CI: lint, test, Docker smoke test, TF validate
├── Dockerfile             # Multi-stage, non-root
└── docker-compose.yml     # API + Prometheus + Grafana
```

## What this demonstrates

- **LLM serving with observability first** — latency percentiles, token
  throughput, and error tracking are built into the service, not bolted on.
- **Production-minded defaults** — non-root containers, health probes,
  resource limits, autoscaling, structured logs with request IDs.
- **Infrastructure as code** — modular Terraform for the platform, Kustomize
  manifests for the workload, everything reviewable in Git.
- **CI that verifies behaviour** — lint, unit/API tests, a container smoke
  test against the real endpoints, and Terraform validation on every push.
- **Graceful degradation** — mock fallback keeps the service (and the whole
  observability pipeline) runnable anywhere, including CI.

## License

MIT — see [LICENSE](LICENSE).
