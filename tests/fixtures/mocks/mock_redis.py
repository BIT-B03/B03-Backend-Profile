import fakeredis
import pytest

from app import extensions as ext


@pytest.fixture(scope="function")
def mock_redis(monkeypatch):
    """Provide an isolated in-memory FakeRedis client wired into app.extensions."""
    client = fakeredis.FakeRedis()
    monkeypatch.setattr(ext, "redis_client", client)
    try:
        yield client
    finally:
        client.flushall()
