"""API tests — run entirely in mock mode, no model downloads needed."""


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["mode"] == "mock"
    assert body["model"] == "mock-llm"


def test_generate_mock(client):
    response = client.post("/generate", json={"prompt": "Explain Kubernetes in one sentence."})
    assert response.status_code == 200
    body = response.json()
    assert body["text"]
    assert body["mode"] == "mock"
    assert body["prompt_tokens"] > 0
    assert body["completion_tokens"] > 0
    assert body["latency_seconds"] >= 0


def test_generate_respects_max_new_tokens(client):
    response = client.post("/generate", json={"prompt": "hello", "max_new_tokens": 3})
    assert response.status_code == 200
    assert response.json()["completion_tokens"] <= 3


def test_generate_rejects_empty_prompt(client):
    response = client.post("/generate", json={"prompt": ""})
    assert response.status_code == 422


def test_metrics_exposes_prometheus_series(client):
    # Generate traffic first so counters have samples.
    client.post("/generate", json={"prompt": "metrics smoke test"})
    response = client.get("/metrics")
    assert response.status_code == 200
    body = response.text
    for series in (
        "llm_requests_total",
        "llm_request_latency_seconds",
        "llm_tokens_generated_total",
        "llm_prompt_tokens_total",
        "llm_model_load_time_seconds",
        "llm_model_info",
    ):
        assert series in body, f"missing metric series: {series}"


def test_request_id_header_is_returned(client):
    response = client.get("/health", headers={"x-request-id": "test-request-123"})
    assert response.headers["x-request-id"] == "test-request-123"
