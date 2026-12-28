import pytest

pytestmark = pytest.mark.e2e


def test_e2e_request_id_and_global_error_handlers_for_400_404_405_413(
    app, client, superuser_headers, monkeypatch
):
    # Happy path propagates or assigns X-Request-ID
    res_200 = client.get("/api/userPublic/users", headers={"X-Request-ID": "e2e-ok-trace"})
    assert res_200.status_code == 200
    assert res_200.headers["X-Request-ID"] == "e2e-ok-trace"

    # Unknown route returns JSON 404 (not Werkzeug HTML) with matching X-Request-ID
    res_404 = client.get("/api/does-not-exist", headers={"X-Request-ID": "e2e-404-trace"})
    assert res_404.status_code == 404
    assert res_404.is_json
    assert res_404.headers["X-Request-ID"] == "e2e-404-trace"
    assert res_404.get_json()["request_id"] == "e2e-404-trace"
    assert res_404.get_json()["success"] is False

    # Disallowed method returns JSON 405 with matching X-Request-ID
    res_405 = client.delete("/api/userPublic/users", headers={"X-Request-ID": "e2e-405-trace"})
    assert res_405.status_code == 405
    assert res_405.is_json
    assert res_405.headers["X-Request-ID"] == "e2e-405-trace"
    assert res_405.get_json()["request_id"] == "e2e-405-trace"

    # Centralized decode_id_or_abort across user, project, and admin routes
    for path in (
        "/api/userPublic/users/tampered-id",
        "/api/projectPublic/projects/tampered-id",
    ):
        res_400 = client.get(path, headers={"X-Request-ID": "e2e-id-400"})
        assert res_400.status_code == 400
        assert res_400.get_json()["message"] == "Invalid or tampered ID"
        assert res_400.get_json()["request_id"] == "e2e-id-400"

    res_admin_400 = client.get(
        "/api/admin/members/tampered-id",
        headers={**superuser_headers, "X-Request-ID": "e2e-admin-400"},
    )
    assert res_admin_400.status_code == 400
    assert res_admin_400.get_json()["message"] == "Invalid or tampered ID"
    assert res_admin_400.get_json()["request_id"] == "e2e-admin-400"

    # Payload exceeding MAX_CONTENT_LENGTH returns JSON 413 with request_id
    monkeypatch.setitem(app.config, "MAX_CONTENT_LENGTH", 64)
    res_413 = client.post(
        "/api/auth/forgot-password",
        data=b'{"email": "' + (b"a" * 200) + b'@example.test"}',
        content_type="application/json",
        headers={"X-Request-ID": "e2e-413-trace"},
    )
    assert res_413.status_code == 413
    assert res_413.is_json
    assert res_413.headers["X-Request-ID"] == "e2e-413-trace"
    assert res_413.get_json()["request_id"] == "e2e-413-trace"


def test_e2e_invalid_jwt_correlation_and_sanitization(client):
    res_bad_jwt = client.get(
        "/api/user/me",
        headers={"Authorization": "Bearer malformed.token.value", "X-Request-ID": "e2e-jwt-401"},
    )
    assert res_bad_jwt.status_code == 401
    assert res_bad_jwt.headers["X-Request-ID"] == "e2e-jwt-401"
    body_jwt = res_bad_jwt.get_json()
    assert body_jwt["request_id"] == "e2e-jwt-401"
    assert body_jwt["success"] is False
    assert "error" not in body_jwt
