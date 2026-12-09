import io
import os
from urllib.parse import parse_qs, urlparse

import pytest
from flask import request
from werkzeug.security import check_password_hash

from app import create_app
from app import extensions as ext
from app.models import Pelamar, User
from app.utils.auth import token_key
from app.utils.rate_limit import get_client_ip
from tests.factories import create_pelamar, create_user, set_app_setting

pytestmark = pytest.mark.integration


def _extract_reset_token(reset_link: str) -> str:
    query = parse_qs(urlparse(reset_link).query)
    return query['token'][0]


def test_production_secret_key_guard_enforced(monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'production')
    monkeypatch.setenv('DATABASE_URL', 'sqlite:///:memory:')

    for bad_secret in ['', '   ', 'super-secret-key', 'too-short-secret-12345']:
        with pytest.raises(RuntimeError, match='Invalid SECRET_KEY for production'):
            create_app(
                config_object='config.Config',
                config_override={'TESTING': False, 'DEBUG': False, 'SECRET_KEY': bad_secret},
            )

    # Allowed in development mode even with short key (prevent side-effects via monkeypatch)
    monkeypatch.setenv('FLASK_ENV', 'development')
    monkeypatch.setattr(os, 'makedirs', lambda *a, **kw: None)
    dev_app = create_app(
        config_object='config.Config',
        config_override={
            'TESTING': False,
            'DEBUG': False,
            'ENABLE_SCHEDULER': False,
            'SECRET_KEY': 'dev-short-key',
            'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
        },
    )
    assert dev_app.config['SECRET_KEY'] == 'dev-short-key'

    # Allowed in production mode when SECRET_KEY >= 32 characters
    monkeypatch.setenv('FLASK_ENV', 'production')
    prod_app = create_app(
        config_object='config.Config',
        config_override={
            'TESTING': False,
            'DEBUG': False,
            'ENABLE_SCHEDULER': False,
            'SECRET_KEY': 'prod-valid-secret-key-at-least-32-chars!!',
            'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
        },
    )
    assert len(prod_app.config['SECRET_KEY']) >= 32


def test_proxy_fix_and_get_client_ip_behavior():
    direct_app = create_app(
        config_object='config.TestingConfig',
        config_override={'TRUSTED_PROXY_COUNT': 0},
    )

    @direct_app.route('/_ip_test')
    def _ip_direct():
        return {'ip': get_client_ip(request)}

    res_direct = direct_app.test_client().get(
        '/_ip_test',
        headers={'X-Forwarded-For': '203.0.113.99'},
        environ_base={'REMOTE_ADDR': '10.0.0.5'},
    )
    assert res_direct.get_json()['ip'] == '10.0.0.5'

    proxied_app = create_app(
        config_object='config.TestingConfig',
        config_override={'TRUSTED_PROXY_COUNT': 1},
    )

    @proxied_app.route('/_ip_test')
    def _ip_proxied():
        return {'ip': get_client_ip(request)}

    res_proxied = proxied_app.test_client().get(
        '/_ip_test',
        headers={'X-Forwarded-For': '203.0.113.99'},
        environ_base={'REMOTE_ADDR': '10.0.0.5'},
    )
    assert res_proxied.get_json()['ip'] == '203.0.113.99'


def test_register_stores_basename_cv_and_validates_pdf_magic_bytes(
    client,
    db_session,
    isolated_storage,
):
    set_app_setting(db_session, 'default_generation', 2025)

    bad_pdf = client.post(
        '/api/auth/register',
        data={
            'name': 'Calon Anggota',
            'username': 'calon_badpdf',
            'password': 'StrongPassword1!',
            'confirm_password': 'StrongPassword1!',
            'email': 'badpdf@example.test',
            'cv_file': (io.BytesIO(b'not-a-pdf-header'), 'cv.pdf'),
        },
        content_type='multipart/form-data',
    )
    assert bad_pdf.status_code == 400
    assert list(isolated_storage['cv'].iterdir()) == []

    good = client.post(
        '/api/auth/register',
        data={
            'name': 'Calon Valid',
            'username': 'calon_valid',
            'password': 'StrongPassword1!',
            'confirm_password': 'StrongPassword1!',
            'email': 'valid@example.test',
            'bio': 'Siap berkontribusi',
            'cv_file': (io.BytesIO(b'%PDF-1.4\n%fake-pdf-body'), 'resume.pdf'),
        },
        content_type='multipart/form-data',
    )
    assert good.status_code == 201
    payload = good.get_json()
    assert payload['hashed_id']
    assert payload['user_id'] is not None

    applicant = Pelamar.query.filter_by(username='calon_valid').one()
    assert '/' not in applicant.cv_file and '\\' not in applicant.cv_file
    assert (isolated_storage['cv'] / applicant.cv_file).exists()
    assert check_password_hash(applicant.password, 'StrongPassword1!')


def test_register_rollback_deletes_saved_cv_on_commit_failure(
    client,
    db_session,
    isolated_storage,
    mocker,
):
    set_app_setting(db_session, 'default_generation', 2025)
    mocker.patch.object(db_session, 'commit', side_effect=RuntimeError('db write crash'))

    res = client.post(
        '/api/auth/register',
        data={
            'name': 'Calon Gagal',
            'username': 'calon_fail',
            'password': 'StrongPassword1!',
            'confirm_password': 'StrongPassword1!',
            'email': 'fail@example.test',
            'cv_file': (io.BytesIO(b'%PDF-1.7\nbody'), 'cv.pdf'),
        },
        content_type='multipart/form-data',
    )

    assert res.status_code == 500
    assert 'db write crash' not in res.get_json()['error']
    assert list(isolated_storage['cv'].iterdir()) == []


def test_register_checks_duplicate_against_both_user_and_pelamar(client, db_session):
    set_app_setting(db_session, 'default_generation', 2025)
    existing_user = create_user(db_session, username='taken_user', email='taken_user@example.test')
    existing_pelamar = create_pelamar(db_session, username='taken_pelamar', email='taken_pelamar@example.test')

    for uname, mail in [
        (existing_user.username, 'fresh1@example.test'),
        ('fresh_u1', existing_user.email),
        (existing_pelamar.username, 'fresh2@example.test'),
        ('fresh_u2', existing_pelamar.email),
    ]:
        resp = client.post(
            '/api/auth/register',
            data={
                'name': 'Dup Check',
                'username': uname,
                'password': 'StrongPassword1!',
                'confirm_password': 'StrongPassword1!',
                'email': mail,
                'cv_file': (io.BytesIO(b'%PDF-1.4\n'), 'cv.pdf'),
            },
            content_type='multipart/form-data',
        )
        assert resp.status_code == 400


def test_logout_revokes_jwt_and_allows_fail_open_when_redis_unavailable(
    client,
    db_session,
    mock_redis,
    monkeypatch,
):
    user = create_user(db_session, username='logout_user', password='StrongPassword1!')

    login_res = client.post(
        '/api/auth/login',
        json={'username': user.username, 'password': 'StrongPassword1!'},
    )
    assert login_res.status_code == 200
    token = login_res.get_json()['access_token']
    headers = {'Authorization': f'Bearer {token}'}

    assert client.get('/api/user/me', headers=headers).status_code == 200

    logout_res = client.post('/api/auth/logout', headers=headers)
    assert logout_res.status_code == 200

    # Revoked token is rejected on subsequent request
    assert client.get('/api/user/me', headers=headers).status_code == 401

    # Fail-open when Redis is unavailable
    monkeypatch.setattr(ext, 'redis_client', None)
    assert client.get('/api/user/me', headers=headers).status_code == 200


def test_full_password_reset_lifecycle_and_anti_enumeration(
    client,
    db_session,
    mock_redis,
    mock_email_service,
):
    user = create_user(
        db_session,
        username='reset_flow_user',
        email='reset_flow@example.test',
        password='OldStrongPassword1!',
    )

    # Anti-enumeration: unknown email still returns generic 200 without sending email
    unknown_res = client.post('/api/auth/forgot-password', json={'email': 'nobody@example.test'})
    assert unknown_res.status_code == 200
    assert len(mock_email_service.outbox) == 0

    # Registered email sends email and stores hashed token in Redis
    known_res = client.post('/api/auth/forgot-password', json={'email': user.email})
    assert known_res.status_code == 200
    assert len(mock_email_service.outbox) == 1
    raw_token = _extract_reset_token(mock_email_service.outbox[0]['reset_link'])
    assert mock_redis.get(token_key(raw_token)) == user.email.encode('utf-8')

    # Verify token endpoint returns valid=True
    verify_res = client.get(f'/api/auth/verify-reset-token?token={raw_token}')
    assert verify_res.status_code == 200
    assert verify_res.get_json()['valid'] is True

    # Reset password updates DB hash and deletes token atomically
    reset_res = client.post(
        '/api/auth/reset-password',
        json={'token': raw_token, 'new_password': 'NewStrongPassword2@'},
    )
    assert reset_res.status_code == 200
    assert mock_redis.get(token_key(raw_token)) is None

    # Replay attempt fails
    replay_res = client.post(
        '/api/auth/reset-password',
        json={'token': raw_token, 'new_password': 'AnotherPassword3#'},
    )
    assert replay_res.status_code == 400

    # Old password fails, new password succeeds
    assert (
        client.post(
            '/api/auth/login',
            json={'username': user.username, 'password': 'OldStrongPassword1!'},
        ).status_code
        == 401
    )
    assert (
        client.post(
            '/api/auth/login',
            json={'username': user.username, 'password': 'NewStrongPassword2@'},
        ).status_code
        == 200
    )


def test_reset_password_rejects_when_user_deleted_after_token_issue(
    client,
    db_session,
    mock_redis,
    mock_email_service,
):
    user = create_user(db_session, email='ephemeral@example.test')
    client.post('/api/auth/forgot-password', json={'email': user.email})
    raw_token = _extract_reset_token(mock_email_service.outbox[0]['reset_link'])

    db_session.delete(user)
    db_session.flush()

    res = client.post(
        '/api/auth/reset-password',
        json={'token': raw_token, 'new_password': 'NewStrongPassword2@'},
    )
    assert res.status_code == 400
    assert mock_redis.get(token_key(raw_token)) is None


def test_login_superuser_ignores_empty_config(app, client, monkeypatch):
    monkeypatch.setitem(app.config, 'SUPERADMIN_USERNAME', '')
    monkeypatch.setitem(app.config, 'SUPERADMIN_PASSWORD', '')

    res = client.post('/api/auth/login', json={'username': '', 'password': ''})
    assert res.status_code == 400

    monkeypatch.setitem(app.config, 'SUPERADMIN_USERNAME', 'test_superadmin')
    monkeypatch.setitem(app.config, 'SUPERADMIN_PASSWORD', 'TestSuperPassword123!')

    ok_res = client.post(
        '/api/auth/login',
        json={'username': 'test_superadmin', 'password': 'TestSuperPassword123!'},
    )
    assert ok_res.status_code == 200
    body = ok_res.get_json()
    assert body['role'] == 'superuser'
    assert body['user_id'] is None
    assert User.query.count() == 0
