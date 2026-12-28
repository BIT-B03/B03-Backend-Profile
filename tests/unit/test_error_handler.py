import logging
from datetime import timedelta

import pytest
from flask import Flask
from flask_jwt_extended import JWTManager, create_access_token, jwt_required
from marshmallow import ValidationError as MarshmallowValidationError
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import RequestEntityTooLarge

from app.utils import error_handler
from app.utils.error_handler import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    InternalServerError,
    NotFoundError,
    PayloadTooLargeError,
    RateLimitError,
    ServiceUnavailableError,
    UnauthorizedError,
    ValidationError,
    cleanup_files_on_error,
    decode_id_or_abort,
    error_response,
    get_request_id,
    normalize_request_id,
    register_error_handlers,
    register_jwt_error_handlers,
)
from app.utils.id_hash import encode_id

pytestmark = pytest.mark.unit


def _make_error_app():
    mini_app = Flask(__name__)
    mini_app.config["SECRET_KEY"] = "unit-test-error-handler-secret-key-32bytes"
    mini_app.config["TESTING"] = True
    jwt_mgr = JWTManager(mini_app)

    @jwt_mgr.token_in_blocklist_loader
    def _check_revoked(_header, payload):
        return payload.get("sub") == "revoked-user"

    register_jwt_error_handlers(jwt_mgr)
    register_error_handlers(mini_app)

    @mini_app.route("/ok")
    def ok_route():
        return {"ok": True}, 200

    @mini_app.route("/not-found")
    def not_found_route():
        raise NotFoundError("User tidak ditemukan.", internal_detail="secret missing user_id=987")

    @mini_app.route("/chained-500")
    def chained_500_route():
        try:
            raise RuntimeError("redis-password-secret")
        except RuntimeError as err:
            raise InternalServerError("Layanan sedang bermasalah.") from err

    @mini_app.route("/marshmallow-err")
    def marshmallow_err_route():
        raise MarshmallowValidationError({"email": ["Not a valid email address."]})

    @mini_app.route("/integrity-err")
    def integrity_err_route():
        raise IntegrityError("INSERT", {}, Exception("UNIQUE constraint failed: users.email"))

    @mini_app.route("/too-large")
    def too_large_route():
        raise RequestEntityTooLarge()

    @mini_app.route("/unhandled")
    def unhandled_route():
        raise RuntimeError("SENSITIVE_DB_HOST_LEAK")

    @mini_app.route("/fresh-only")
    @jwt_required(fresh=True)
    def fresh_only_route():
        return {"ok": True}, 200

    return mini_app


@pytest.mark.parametrize(
    "raw,should_reuse",
    [
        ("req-abc_123.xyz", True),
        ("  trace_001  ", True),
        ("", False),
        (None, False),
        ("bad\nnewline", False),
        ("bad\rinjection", False),
        ("bad spaces", False),
        ("x" * 65, False),
    ],
)
def test_normalize_request_id_sanitizes_and_validates(raw, should_reuse):
    result = normalize_request_id(raw)
    if should_reuse:
        assert result == raw.strip()
    else:
        assert len(result) == 32
        assert result != raw


def test_get_request_id_and_exception_status_codes():
    assert get_request_id() == "-"

    mapping = [
        (BadRequestError(), 400),
        (ValidationError(), 400),
        (UnauthorizedError(), 401),
        (ForbiddenError(), 403),
        (NotFoundError(), 404),
        (ConflictError(), 409),
        (PayloadTooLargeError(), 413),
        (RateLimitError(), 429),
        (ServiceUnavailableError(), 503),
        (InternalServerError(), 500),
    ]
    for exc, expected_code in mapping:
        assert exc.status_code == expected_code


def test_error_response_builder_and_decode_id_or_abort():
    mini_app = _make_error_app()
    with mini_app.test_request_context("/api/test", headers={"X-Request-ID": "unit-req-42"}):
        resp, status = error_response("Gagal validasi", 400, detail={"name": ["Wajib"]}, compat_error_key=False)
        assert status == 400
        body = resp.get_json()
        assert body == {
            "success": False,
            "message": "Gagal validasi",
            "request_id": "unit-req-42",
            "detail": {"name": ["Wajib"]},
        }

        compat_resp, _ = error_response(
            "Konflik",
            409,
            extra={"valid": False, "request_id": "cannot-override"},
            compat_error_key=True,
        )
        compat_body = compat_resp.get_json()
        assert compat_body["error"] == "Konflik"
        assert compat_body["valid"] is False
        assert compat_body["request_id"] == "unit-req-42"

        encoded = encode_id(55)
        assert decode_id_or_abort(encoded) == 55
        with pytest.raises(BadRequestError) as exc_info:
            decode_id_or_abort("tampered-hash")
        assert exc_info.value.status_code == 400
        assert exc_info.value.compat_error_key is False


def test_global_handlers_separate_client_response_from_developer_logs(caplog):
    mini_app = _make_error_app()
    client = mini_app.test_client()
    caplog.set_level(logging.WARNING)

    ok_res = client.get("/ok", headers={"X-Request-ID": "ok-trace-1"})
    assert ok_res.status_code == 200
    assert ok_res.headers["X-Request-ID"] == "ok-trace-1"

    unsafe_res = client.get("/ok", headers={"X-Request-ID": "bad header with spaces"})
    assert unsafe_res.headers["X-Request-ID"] != "bad header with spaces"
    assert len(unsafe_res.headers["X-Request-ID"]) == 32

    # AppError 404 hides internal_detail from client, logs it with matching request_id, no Traceback
    nf_res = client.get("/not-found", headers={"X-Request-ID": "nf-trace-2"})
    assert nf_res.status_code == 404
    assert nf_res.headers["X-Request-ID"] == "nf-trace-2"
    nf_body = nf_res.get_json()
    assert nf_body == {
        "success": False,
        "message": "User tidak ditemukan.",
        "request_id": "nf-trace-2",
    }
    assert "user_id=987" not in nf_res.get_data(as_text=True)
    assert "nf-trace-2" in caplog.text
    assert "user_id=987" in caplog.text
    assert "Traceback" not in caplog.text

    # Unhandled 500 logs stack trace + technical detail with matching request_id, returns generic JSON
    caplog.clear()
    err_res = client.get("/unhandled", headers={"X-Request-ID": "srv-trace-3"})
    assert err_res.status_code == 500
    assert err_res.headers["X-Request-ID"] == "srv-trace-3"
    err_body = err_res.get_json()
    assert err_body == {
        "success": False,
        "message": "Terjadi kesalahan server.",
        "request_id": "srv-trace-3",
    }
    assert "SENSITIVE_DB_HOST_LEAK" not in err_res.get_data(as_text=True)
    assert "srv-trace-3" in caplog.text
    assert "SENSITIVE_DB_HOST_LEAK" in caplog.text

    # Chained InternalServerError preserves underlying exception in developer logs
    caplog.clear()
    chained_res = client.get("/chained-500", headers={"X-Request-ID": "chain-trace-4"})
    assert chained_res.status_code == 500
    assert "redis-password-secret" not in chained_res.get_data(as_text=True)
    assert "chain-trace-4" in caplog.text
    assert "redis-password-secret" in caplog.text


def test_global_handlers_map_marshmallow_integrity_http_and_jwt_errors(mocker, caplog):
    mini_app = _make_error_app()
    client = mini_app.test_client()
    caplog.set_level(logging.WARNING)

    val_res = client.get("/marshmallow-err", headers={"X-Request-ID": "val-trace-1"})
    assert val_res.status_code == 400
    assert val_res.get_json()["detail"] == {"email": ["Not a valid email address."]}
    assert val_res.get_json()["request_id"] == "val-trace-1"

    rollback_spy = mocker.spy(error_handler.db.session, "rollback")
    int_res = client.get("/integrity-err", headers={"X-Request-ID": "int-trace-2"})
    assert int_res.status_code == 409
    assert rollback_spy.call_count >= 1
    assert "UNIQUE constraint failed" not in int_res.get_data(as_text=True)
    assert "UNIQUE constraint failed" in caplog.text
    assert "int-trace-2" in caplog.text

    large_res = client.get("/too-large", headers={"X-Request-ID": "large-trace-3"})
    assert large_res.status_code == 413
    assert large_res.get_json()["request_id"] == "large-trace-3"

    missing_res = client.get("/nonexistent-endpoint", headers={"X-Request-ID": "404-trace-4"})
    assert missing_res.status_code == 404
    assert missing_res.content_type == "application/json"
    assert missing_res.get_json()["request_id"] == "404-trace-4"

    method_res = client.post("/ok", headers={"X-Request-ID": "405-trace-5"})
    assert method_res.status_code == 405
    assert method_res.content_type == "application/json"
    assert method_res.get_json()["request_id"] == "405-trace-5"

    # JWT unauthorized / invalid / non-fresh return unified JSON with request_id
    unauth_res = client.get("/fresh-only", headers={"X-Request-ID": "jwt-1"})
    assert unauth_res.status_code == 401
    assert unauth_res.get_json()["request_id"] == "jwt-1"
    assert "error" not in unauth_res.get_json()

    invalid_res = client.get("/fresh-only", headers={"Authorization": "Bearer bad.tok", "X-Request-ID": "jwt-2"})
    assert invalid_res.status_code == 401
    assert invalid_res.get_json()["request_id"] == "jwt-2"

    with mini_app.app_context():
        non_fresh = create_access_token(identity="1", fresh=False)
        expired_tok = create_access_token(identity="1", expires_delta=timedelta(seconds=-5))
        revoked_tok = create_access_token(identity="revoked-user")
    fresh_res = client.get("/fresh-only", headers={"Authorization": f"Bearer {non_fresh}", "X-Request-ID": "jwt-3"})
    assert fresh_res.status_code == 401
    assert fresh_res.get_json()["request_id"] == "jwt-3"

    exp_res = client.get("/fresh-only", headers={"Authorization": f"Bearer {expired_tok}", "X-Request-ID": "jwt-4"})
    assert exp_res.status_code == 401
    assert exp_res.get_json()["request_id"] == "jwt-4"

    rev_res = client.get("/fresh-only", headers={"Authorization": f"Bearer {revoked_tok}", "X-Request-ID": "jwt-5"})
    assert rev_res.status_code == 401
    assert rev_res.get_json()["request_id"] == "jwt-5"


def test_cleanup_files_on_error_and_safe_rollback_never_swallow_silently(mocker, caplog):
    deleted = []
    mocker.patch.object(error_handler, "delete_files", side_effect=lambda paths: deleted.extend(paths))

    with cleanup_files_on_error(["keep_on_success.png"]):
        pass
    assert deleted == []

    with pytest.raises(RuntimeError, match="boom"):
        with cleanup_files_on_error(["orphan.png"]):
            raise RuntimeError("boom")
    assert deleted == ["orphan.png"]

    # _safe_rollback logs failure instead of swallowing silently
    caplog.set_level(logging.ERROR)
    mocker.patch.object(error_handler.db.session, "rollback", side_effect=RuntimeError("rollback fail"))
    error_handler._safe_rollback()
    assert "Database rollback failed" in caplog.text
