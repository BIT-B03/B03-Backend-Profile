import http.client
import smtplib
import urllib.request

import flask
import pytest

from app.utils.statistik_utils import safe_rate

pytestmark = pytest.mark.unit


def test_unit_layer_runs_without_app_context():
    assert flask.has_app_context() is False
    assert safe_rate(2, 4) == 50.0


def test_global_network_blocker_blocks_smtp_and_http_clients():
    with pytest.raises(RuntimeError, match="External network calls are forbidden"):
        smtplib.SMTP("localhost", 25)

    with pytest.raises(RuntimeError, match="External network calls are forbidden"):
        smtplib.SMTP_SSL("localhost", 465)

    with pytest.raises(RuntimeError, match="External network calls are forbidden"):
        urllib.request.urlopen("https://example.com", timeout=1)

    with pytest.raises(RuntimeError, match="External network calls are forbidden"):
        http.client.HTTPConnection("example.com", 80, timeout=1).connect()
