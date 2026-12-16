import os

# Force mock mode before the app (and its settings) are imported.
os.environ.setdefault("MODEL_MODE", "mock")

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client
