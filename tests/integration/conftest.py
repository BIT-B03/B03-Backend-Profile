import pytest


@pytest.fixture(autouse=True)
def _integration_isolation(db_session, mock_redis, mock_email_service, isolated_storage):
    """Automatically enforce DB savepoint, FakeRedis, mock email, and tmp_path storage."""
    yield
