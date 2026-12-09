import http.client
import smtplib
import urllib.request

import pytest

pytest_plugins = [
    "tests.fixtures.app",
    "tests.fixtures.database",
    "tests.fixtures.mocks.mock_redis",
    "tests.fixtures.mocks.mock_email",
    "tests.fixtures.mocks.mock_storage",
]


@pytest.fixture(autouse=True)
def block_external_network(monkeypatch):
    """Enforce Zero External Network Policy across all test layers using stdlib + optional clients."""

    def _blocked(*args, **kwargs):
        raise RuntimeError("External network calls are forbidden in tests")

    monkeypatch.setattr(smtplib, "SMTP", _blocked)
    monkeypatch.setattr(smtplib, "SMTP_SSL", _blocked)
    monkeypatch.setattr(urllib.request, "urlopen", _blocked)
    monkeypatch.setattr(http.client.HTTPConnection, "connect", _blocked)
    monkeypatch.setattr(http.client.HTTPSConnection, "connect", _blocked)

    try:
        import requests

        monkeypatch.setattr(requests.Session, "request", _blocked)
    except ImportError:
        pass

    try:
        import httpx

        monkeypatch.setattr(httpx.Client, "send", _blocked)
        monkeypatch.setattr(httpx.AsyncClient, "send", _blocked)
    except ImportError:
        pass
