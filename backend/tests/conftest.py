import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + (tmp_path / "t.db").as_posix())
    monkeypatch.setenv("BOOTSTRAP_EXAMPLES", "0")
    monkeypatch.setenv("DEV_API_KEY", "test-key")
    monkeypatch.setenv("NEO4J_URI", "")
    monkeypatch.setenv("WEAVIATE_URL", "")
    monkeypatch.setenv("REDIS_URL", "")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("IMN_QUEUE", "inline")
    from app.main import create_app

    return TestClient(create_app())
