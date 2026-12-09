import pytest

from tests.factories import create_user

pytestmark = pytest.mark.e2e


def test_e2e_client_shares_savepoint_and_accepts_jwt_headers(client, db_session, make_auth_headers):
    user = create_user(db_session, username="e2e_smoke_user")
    headers = make_auth_headers(user)

    resp = client.get("/api/user/me", headers=headers)

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["data"]["username"] == "e2e_smoke_user"


def test_e2e_superuser_headers_access_admin_settings(client, superuser_headers):
    resp = client.get("/api/admin/settings/pelamar-retention", headers=superuser_headers)

    assert resp.status_code == 200
    assert resp.get_json() == {"days": 30}


def test_e2e_unauthenticated_request_is_rejected(client):
    resp = client.get("/api/user/me")
    assert resp.status_code == 401
