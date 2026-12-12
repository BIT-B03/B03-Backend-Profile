import hashlib
import time
from datetime import timedelta

import fakeredis
import pytest
from flask import Flask, jsonify
from flask_jwt_extended import JWTManager, create_access_token

from app import extensions as ext
from app.utils.auth import (
    is_token_revoked,
    jwt_blocklist_key,
    jwt_required_custom,
    position_required,
    revoke_jwt_token,
    role_and_position_required,
    role_or_position_required,
    role_required,
    token_key,
    validate_password_strength,
)

pytestmark = pytest.mark.unit


def _make_jwt_app():
    mini_app = Flask(__name__)
    mini_app.config['SECRET_KEY'] = 'unit-test-jwt-secret-key-at-least-32-bytes'
    mini_app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=12)
    JWTManager(mini_app)

    @mini_app.route('/custom-bare')
    @jwt_required_custom
    def custom_bare():
        return jsonify({'ok': True}), 200

    @mini_app.route('/custom-called')
    @jwt_required_custom()
    def custom_called():
        return jsonify({'ok': True}), 200

    @mini_app.route('/role-admin')
    @role_required('admin', 'superuser')
    def role_admin():
        return jsonify({'ok': True}), 200

    @mini_app.route('/pos-coord')
    @position_required('Coordinator', 'Co-Coordinator')
    def pos_coord():
        return jsonify({'ok': True}), 200

    @mini_app.route('/role-and-pos')
    @role_and_position_required(roles=['admin'], positions=['Mentor'])
    def role_and_pos():
        return jsonify({'ok': True}), 200

    @mini_app.route('/role-or-pos')
    @role_or_position_required(roles=['admin'], positions=['Co-Coordinator', 'Mentor'])
    def role_or_pos():
        return jsonify({'ok': True}), 200

    return mini_app


def test_token_key_is_deterministic_sha256():
    raw = 'sample-reset-token'
    expected = f"reset_password_token:{hashlib.sha256(raw.encode('utf-8')).hexdigest()}"
    assert token_key(raw) == expected
    assert token_key(raw) != token_key('other-token')


@pytest.mark.parametrize(
    'password,expected_ok',
    [
        (None, False),
        ('', False),
        ('Short1!', False),
        ('alllowercase1!', False),
        ('ALLUPPERCASE1!', False),
        ('NoDigitsHere!', False),
        ('NoSymbols123', False),
        ('ValidPass 123', False),
        ('StrongPass1!', True),
        ('Abcdefg#9', True),
    ],
)
def test_validate_password_strength(password, expected_ok):
    ok, msg = validate_password_strength(password)
    assert ok is expected_ok
    if expected_ok:
        assert msg is None
    else:
        assert isinstance(msg, str) and len(msg) > 0


def test_jwt_blocklist_helpers_with_fakeredis_and_fallbacks(monkeypatch):
    mini_app = _make_jwt_app()
    fake = fakeredis.FakeRedis()

    with mini_app.app_context():
        assert jwt_blocklist_key('jti-1') == 'jwt_blocklist:jti-1'
        assert revoke_jwt_token(None) is False
        assert is_token_revoked(None) is False

        monkeypatch.setattr(ext, 'redis_client', None)
        assert revoke_jwt_token('jti-1', time.time() + 60) is False
        assert is_token_revoked('jti-1') is False

        monkeypatch.setattr(ext, 'redis_client', fake)
        assert revoke_jwt_token('jti-1', time.time() + 120) is True
        assert is_token_revoked('jti-1') is True
        assert is_token_revoked('jti-other') is False
        assert fake.ttl('jwt_blocklist:jti-1') > 0

        assert revoke_jwt_token('jti-default-exp') is True
        assert fake.ttl('jwt_blocklist:jti-default-exp') > 0

        class _BrokenRedis:
            def setex(self, *args, **kwargs):
                raise RuntimeError('redis down')

            def get(self, *args, **kwargs):
                raise RuntimeError('redis down')

        monkeypatch.setattr(ext, 'redis_client', _BrokenRedis())
        assert revoke_jwt_token('jti-2', time.time() + 60) is False
        assert is_token_revoked('jti-2') is False


def test_decorators_allow_and_scrub_401_errors():
    mini_app = _make_jwt_app()
    client = mini_app.test_client()

    with mini_app.app_context():
        admin_mentor_token = create_access_token(
            identity='1',
            additional_claims={'role': ' ADMIN ', 'position': 'Mentor'},
        )
        co_coord_token = create_access_token(
            identity='2',
            additional_claims={'role': 'user', 'position': 'Co-coordinator'},
        )
        empty_claims_token = create_access_token(identity='3')

    for path in ['/custom-bare', '/custom-called', '/role-admin', '/pos-coord', '/role-and-pos', '/role-or-pos']:
        unauth = client.get(path)
        assert unauth.status_code == 401
        payload = unauth.get_json()
        assert payload['success'] is False
        assert 'error' not in payload

    assert client.get('/custom-bare', headers={'Authorization': f'Bearer {admin_mentor_token}'}).status_code == 200
    assert client.get('/custom-called', headers={'Authorization': f'Bearer {admin_mentor_token}'}).status_code == 200
    assert client.get('/role-admin', headers={'Authorization': f'Bearer {admin_mentor_token}'}).status_code == 200
    assert client.get('/role-and-pos', headers={'Authorization': f'Bearer {admin_mentor_token}'}).status_code == 200

    # Case-insensitive normalization: 'Co-coordinator' matches 'Co-Coordinator'
    assert client.get('/pos-coord', headers={'Authorization': f'Bearer {co_coord_token}'}).status_code == 200
    assert client.get('/role-or-pos', headers={'Authorization': f'Bearer {co_coord_token}'}).status_code == 200

    # Missing claims or insufficient role/position return 403
    assert client.get('/role-admin', headers={'Authorization': f'Bearer {empty_claims_token}'}).status_code == 403
    assert client.get('/pos-coord', headers={'Authorization': f'Bearer {empty_claims_token}'}).status_code == 403
    assert client.get('/role-admin', headers={'Authorization': f'Bearer {co_coord_token}'}).status_code == 403
    assert client.get('/pos-coord', headers={'Authorization': f'Bearer {admin_mentor_token}'}).status_code == 403
    assert client.get('/role-and-pos', headers={'Authorization': f'Bearer {co_coord_token}'}).status_code == 403
    assert client.get('/role-or-pos', headers={'Authorization': f'Bearer {empty_claims_token}'}).status_code == 403
