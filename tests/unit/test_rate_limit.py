import fakeredis
import pytest
from flask import Flask, request

from app.utils.rate_limit import acquire_cooldown, allow_window, email_key_id, get_client_ip, ip_key_id

pytestmark = pytest.mark.unit


def test_key_id_helpers_normalize_and_hash():
    assert email_key_id('  User@Example.COM ') == email_key_id('user@example.com')
    assert ip_key_id(' 127.0.0.1 ') == ip_key_id('127.0.0.1')
    assert ip_key_id(None) == ip_key_id('')


def test_get_client_ip_ignores_spoofed_xff_header():
    mini_app = Flask(__name__)

    with mini_app.test_request_context(
        '/test',
        headers={'X-Forwarded-For': '1.2.3.4, 5.6.7.8'},
        environ_base={'REMOTE_ADDR': '192.168.10.25'},
    ):
        assert get_client_ip(request) == '192.168.10.25'

    with mini_app.test_request_context('/test', environ_base={'REMOTE_ADDR': ''}):
        assert get_client_ip(request) == 'unknown'


def test_acquire_cooldown_with_fakeredis_and_error_fallback():
    fake = fakeredis.FakeRedis()

    ok1, ttl1 = acquire_cooldown(fake, 'rl:cool:test', 60)
    assert ok1 is True
    assert ttl1 == 60

    ok2, ttl2 = acquire_cooldown(fake, 'rl:cool:test', 60)
    assert ok2 is False
    assert 1 <= ttl2 <= 60

    class _ZeroTtlRedis:
        def set(self, **kwargs):
            return False

        def ttl(self, key):
            return -1

    ok3, ttl3 = acquire_cooldown(_ZeroTtlRedis(), 'rl:cool:test', 45)
    assert ok3 is False
    assert ttl3 == 45

    class _BrokenRedis:
        def set(self, **kwargs):
            raise RuntimeError('connection refused')

    ok_err, ttl_err = acquire_cooldown(_BrokenRedis(), 'rl:cool:test', 60)
    assert (ok_err, ttl_err) == (True, 0)


def test_allow_window_with_fakeredis_and_error_fallback():
    fake = fakeredis.FakeRedis()

    ok1, ttl1 = allow_window(fake, 'rl:win:test', 2, 120)
    ok2, ttl2 = allow_window(fake, 'rl:win:test', 2, 120)
    ok3, ttl3 = allow_window(fake, 'rl:win:test', 2, 120)

    assert ok1 is True and ttl1 == 120
    assert ok2 is True and 1 <= ttl2 <= 120
    assert ok3 is False and 1 <= ttl3 <= 120

    class _BrokenPipelineRedis:
        def pipeline(self):
            raise RuntimeError('connection lost')

    ok_err, ttl_err = allow_window(_BrokenPipelineRedis(), 'rl:win:test', 2, 120)
    assert (ok_err, ttl_err) == (True, 0)
