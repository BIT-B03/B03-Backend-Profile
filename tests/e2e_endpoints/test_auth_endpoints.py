import io

import pytest

from app import extensions as ext
from tests.factories import create_user, set_app_setting

pytestmark = pytest.mark.e2e


def test_e2e_register_validation_and_rate_limit(app, client, db_session, mock_redis, monkeypatch):
    set_app_setting(db_session, 'default_generation', 2025)

    # Missing fields
    assert client.post('/api/auth/register', data={}, content_type='multipart/form-data').status_code == 400

    # User-supplied generation forbidden
    res_gen = client.post(
        '/api/auth/register',
        data={
            'name': 'User Gen',
            'username': 'user_gen',
            'password': 'StrongPassword1!',
            'confirm_password': 'StrongPassword1!',
            'generation': '2024',
            'cv_file': (io.BytesIO(b'%PDF-1.4\n'), 'cv.pdf'),
        },
        content_type='multipart/form-data',
    )
    assert res_gen.status_code == 400

    # Weak password rejected
    res_weak = client.post(
        '/api/auth/register',
        data={
            'name': 'User Weak',
            'username': 'user_weak',
            'password': 'password',
            'confirm_password': 'password',
            'cv_file': (io.BytesIO(b'%PDF-1.4\n'), 'cv.pdf'),
        },
        content_type='multipart/form-data',
    )
    assert res_weak.status_code == 400

    # Password mismatch rejected
    res_mismatch = client.post(
        '/api/auth/register',
        data={
            'name': 'User Mismatch',
            'username': 'user_mismatch',
            'password': 'StrongPassword1!',
            'confirm_password': 'DifferentPassword1!',
            'cv_file': (io.BytesIO(b'%PDF-1.4\n'), 'cv.pdf'),
        },
        content_type='multipart/form-data',
    )
    assert res_mismatch.status_code == 400

    # Unset default_generation rejected
    db_session.query(type(set_app_setting(db_session, 'default_generation', 0))).filter_by(
        key='default_generation'
    ).delete()
    db_session.flush()
    res_nogen = client.post(
        '/api/auth/register',
        data={
            'name': 'No Gen',
            'username': 'no_gen',
            'password': 'StrongPassword1!',
            'confirm_password': 'StrongPassword1!',
            'cv_file': (io.BytesIO(b'%PDF-1.4\n'), 'cv.pdf'),
        },
        content_type='multipart/form-data',
    )
    assert res_nogen.status_code == 400

    # Rate limit enforced on register (reset counter before verifying limit=1)
    mock_redis.flushall()
    monkeypatch.setitem(app.config, 'AUTH_REGISTER_PER_IP_LIMIT', 1)
    assert (
        client.post('/api/auth/register', data={}, content_type='multipart/form-data').status_code
        == 400
    )
    assert (
        client.post('/api/auth/register', data={}, content_type='multipart/form-data').status_code
        == 429
    )


def test_e2e_login_and_rate_limit_and_privacy_scrubbing(
    app,
    client,
    db_session,
    mock_redis,
    monkeypatch,
    caplog,
):
    secret_pw = 'SuperSecretUserPass9!'
    user = create_user(db_session, username='e2e_login_user', password=secret_pw, role='user', position='Members')

    with caplog.at_level('INFO'):
        assert client.post('/api/auth/login', data='not-json', content_type='application/json').status_code == 400
        assert client.post('/api/auth/login', json={'username': user.username}).status_code == 400

        bad = client.post('/api/auth/login', json={'username': user.username, 'password': 'WrongPassword1!'})
        assert bad.status_code == 401

        good = client.post('/api/auth/login', json={'username': user.username, 'password': secret_pw})
        assert good.status_code == 200
        body = good.get_json()
        assert body['hashed_id']
        assert body['role'] == 'user'
        assert 'password' not in body

    assert secret_pw not in caplog.text
    assert app.config['SECRET_KEY'] not in caplog.text

    mock_redis.flushall()
    monkeypatch.setitem(app.config, 'AUTH_LOGIN_PER_IP_LIMIT', 1)
    assert client.post('/api/auth/login', json={'username': 'x', 'password': 'y'}).status_code == 401
    assert client.post('/api/auth/login', json={'username': 'x', 'password': 'y'}).status_code == 429


def test_e2e_logout_requires_auth_and_invalidates_token(client, db_session):
    assert client.post('/api/auth/logout').status_code == 401

    user = create_user(db_session, username='e2e_logout_u', password='StrongPassword1!')
    token = client.post('/api/auth/login', json={'username': user.username, 'password': 'StrongPassword1!'}).get_json()[
        'access_token'
    ]
    headers = {'Authorization': f'Bearer {token}'}

    assert client.post('/api/auth/logout', headers=headers).status_code == 200
    me_res = client.get('/api/user/me', headers=headers)
    assert me_res.status_code == 401
    assert 'error' not in me_res.get_json()


def test_e2e_forgot_password_rate_limits_and_edge_cases(app, client, db_session, monkeypatch):
    # Invalid email and missing Redis both return generic 200
    assert client.post('/api/auth/forgot-password', json={'email': 'invalid-email'}).status_code == 200

    orig_redis = ext.redis_client
    monkeypatch.setattr(ext, 'redis_client', None)
    assert client.post('/api/auth/forgot-password', json={'email': 'a@b.test'}).status_code == 200
    monkeypatch.setattr(ext, 'redis_client', orig_redis)

    # 1) Cooldown 429
    assert client.post('/api/auth/forgot-password', json={'email': 'cool@example.test'}).status_code == 200
    assert client.post('/api/auth/forgot-password', json={'email': 'cool@example.test'}).status_code == 429

    # 2) Per-email window 429 (cooldown 0 so per-email window is reached)
    monkeypatch.setitem(app.config, 'FP_EMAIL_COOLDOWN_SECONDS', 0)
    monkeypatch.setitem(app.config, 'FP_PER_EMAIL_LIMIT', 1)
    assert client.post('/api/auth/forgot-password', json={'email': 'winmail@example.test'}).status_code == 200
    assert client.post('/api/auth/forgot-password', json={'email': 'winmail@example.test'}).status_code == 429

    # 3) Daily limit 429
    monkeypatch.setitem(app.config, 'FP_PER_EMAIL_LIMIT', 10)
    monkeypatch.setitem(app.config, 'FP_PER_EMAIL_DAILY_LIMIT', 1)
    assert client.post('/api/auth/forgot-password', json={'email': 'dailymail@example.test'}).status_code == 200
    assert client.post('/api/auth/forgot-password', json={'email': 'dailymail@example.test'}).status_code == 429

    # 4) Per-IP 429
    monkeypatch.setitem(app.config, 'FP_PER_IP_LIMIT', 1)
    assert client.post('/api/auth/forgot-password', json={'email': 'ip2@example.test'}).status_code == 429


def test_e2e_verify_and_reset_password_edge_cases_and_scrubbing(
    app,
    client,
    monkeypatch,
    mocker,
    caplog,
):
    assert client.get('/api/auth/verify-reset-token').status_code == 400
    assert client.get('/api/auth/verify-reset-token?token=nonexistent').status_code == 400

    assert client.post('/api/auth/reset-password', json={}).status_code == 400
    assert client.post('/api/auth/reset-password', json={'token': 'abc', 'new_password': 'weak'}).status_code == 400

    # Redis error scrubbed safely on verify & reset
    broken_redis = mocker.MagicMock()
    broken_redis.pipeline.return_value.__enter__.return_value.execute.return_value = (1, 900)
    broken_redis.get.side_effect = RuntimeError('redis secret internal host:6379')
    monkeypatch.setattr(ext, 'redis_client', broken_redis)

    v_err = client.get('/api/auth/verify-reset-token?token=abc')
    assert v_err.status_code == 500
    assert 'redis secret internal' not in v_err.get_json()['message']

    r_err = client.post('/api/auth/reset-password', json={'token': 'abc', 'new_password': 'StrongPassword1!'})
    assert r_err.status_code == 500
    assert 'redis secret internal' not in r_err.get_json()['error']

    # Redis None handling
    monkeypatch.setattr(ext, 'redis_client', None)
    assert client.get('/api/auth/verify-reset-token?token=abc').status_code == 400
    assert (
        client.post('/api/auth/reset-password', json={'token': 'abc', 'new_password': 'StrongPassword1!'}).status_code
        == 503
    )

    # Rate limits on verify & reset
    import fakeredis

    monkeypatch.setattr(ext, 'redis_client', fakeredis.FakeRedis())
    monkeypatch.setitem(app.config, 'AUTH_VERIFY_TOKEN_PER_IP_LIMIT', 1)
    assert client.get('/api/auth/verify-reset-token?token=abc').status_code == 400
    assert client.get('/api/auth/verify-reset-token?token=abc').status_code == 429

    monkeypatch.setitem(app.config, 'AUTH_RESET_PASSWORD_PER_IP_LIMIT', 1)
    assert (
        client.post('/api/auth/reset-password', json={'token': 'abc', 'new_password': 'StrongPassword1!'}).status_code
        == 400
    )
    assert (
        client.post('/api/auth/reset-password', json={'token': 'abc', 'new_password': 'StrongPassword1!'}).status_code
        == 429
    )


def test_e2e_debug_email_preview_blocked_by_default_and_escaped_when_enabled(app, client, monkeypatch):
    assert client.get('/api/auth/debug/email-preview').status_code == 404

    monkeypatch.setitem(app.config, 'ENABLE_EMAIL_DEBUG_ROUTES', True)

    res_reset = client.get('/api/auth/debug/email-preview?type=reset')
    assert res_reset.status_code == 200
    assert 'text/html' in res_reset.content_type

    res_accepted = client.get('/api/auth/debug/email-preview?type=accepted&name=%3Cscript%3Ealert(1)%3C/script%3E')
    assert res_accepted.status_code == 200
    html_text = res_accepted.get_data(as_text=True)
    assert '<script>alert(1)</script>' not in html_text
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html_text

    res_text = client.get('/api/auth/debug/email-preview?type=rejected&format=text&name=Budi&reason=Penuh')
    assert res_text.status_code == 200
    assert 'text/plain' in res_text.content_type
    assert 'Alasan: Penuh' in res_text.get_data(as_text=True)

    assert client.get('/api/auth/debug/email-preview?type=unknown').status_code == 400
