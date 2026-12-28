import json
import logging
import re
import uuid
from contextlib import contextmanager

from flask import current_app, g, has_app_context, has_request_context, jsonify, request
from marshmallow import ValidationError as MarshmallowValidationError
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from app.extensions import db
from app.utils.file_ops import delete_files
from app.utils.id_hash import decode_id

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_LEGACY_ERROR_KEY_BLUEPRINTS = frozenset({"auth", "admin"})
_FALLBACK_LOGGER = logging.getLogger("b03.error_handler")

_HTTP_DEFAULT_MESSAGES = {
    400: "Permintaan tidak valid.",
    401: "Token tidak valid atau telah kedaluwarsa. Silakan login kembali.",
    403: "Anda tidak memiliki izin untuk mengakses resource ini.",
    404: "Resource yang diminta tidak ditemukan.",
    405: "Metode HTTP tidak diizinkan untuk endpoint ini.",
    409: "Terjadi konflik data dengan kondisi saat ini.",
    413: "Ukuran payload atau file melebihi batas maksimum yang diizinkan.",
    429: "Terlalu banyak permintaan. Silakan coba lagi nanti.",
}


class AppError(Exception):

    status_code: int = 400
    default_message: str = "Permintaan tidak dapat diproses."

    def __init__(
        self,
        message: str | None = None,
        *,
        status_code: int | None = None,
        detail=None,
        internal_detail: str | None = None,
        extra: dict | None = None,
        compat_error_key: bool | None = None,
    ):
        resolved_message = message or self.default_message
        super().__init__(resolved_message)
        self.message = resolved_message
        self.status_code = status_code if status_code is not None else self.__class__.status_code
        self.detail = detail
        self.internal_detail = internal_detail
        self.extra = dict(extra) if isinstance(extra, dict) else None
        self.compat_error_key = compat_error_key


class BadRequestError(AppError):
    status_code = 400
    default_message = "Permintaan tidak valid."


class ValidationError(AppError):
    status_code = 400
    default_message = "Validation failed"


class UnauthorizedError(AppError):
    status_code = 401
    default_message = "Token tidak valid atau telah kedaluwarsa. Silakan login kembali."


class ForbiddenError(AppError):
    status_code = 403
    default_message = "Akses ditolak."


class NotFoundError(AppError):
    status_code = 404
    default_message = "Data yang diminta tidak ditemukan."


class ConflictError(AppError):
    status_code = 409
    default_message = "Data konflik atau sudah digunakan."


class PayloadTooLargeError(AppError):
    status_code = 413
    default_message = "Ukuran payload atau file melebihi batas maksimum yang diizinkan."


class RateLimitError(AppError):
    status_code = 429
    default_message = "Terlalu banyak permintaan. Silakan coba lagi nanti."


class ServiceUnavailableError(AppError):
    status_code = 503
    default_message = "Layanan tidak tersedia saat ini."


class InternalServerError(AppError):
    status_code = 500
    default_message = "Terjadi kesalahan server."


def normalize_request_id(raw_value: str | None) -> str:
    if isinstance(raw_value, str):
        candidate = raw_value.strip()
        if _REQUEST_ID_RE.fullmatch(candidate):
            return candidate
    return uuid.uuid4().hex


def get_request_id() -> str:
    if not has_request_context():
        return "-"
    req_id = getattr(g, "request_id", None)
    if not req_id:
        req_id = normalize_request_id(request.headers.get("X-Request-ID"))
        g.request_id = req_id
    return req_id


def _get_logger() -> logging.Logger:
    if has_app_context():
        return current_app.logger
    return _FALLBACK_LOGGER


def _resolve_compat_error_key(explicit: bool | None) -> bool:
    if explicit is not None:
        return explicit
    if has_request_context():
        return getattr(request, "blueprint", None) in _LEGACY_ERROR_KEY_BLUEPRINTS
    return False


def log_structured_error(
    message: str,
    *,
    status_code: int,
    error_type: str,
    internal_detail=None,
    exc: BaseException | None = None,
    include_traceback: bool = False,
) -> None:
    """Emit structured developer log correlated by request_id."""
    record = {
        "request_id": get_request_id(),
        "method": request.method if has_request_context() else None,
        "path": request.path if has_request_context() else None,
        "status_code": status_code,
        "error_type": error_type,
        "message": message,
    }
    if internal_detail is not None:
        record["internal_detail"] = str(internal_detail)

    serialized = json.dumps(record, ensure_ascii=False, default=str)
    logger = _get_logger()
    if include_traceback and exc is not None:
        logger.error("API error %s", serialized, exc_info=(type(exc), exc, exc.__traceback__))
    elif include_traceback:
        logger.exception("API error %s", serialized)
    elif status_code >= 500:
        logger.error("API error %s", serialized)
    else:
        logger.warning("API error %s", serialized)


def error_response(
    message: str,
    status_code: int = 400,
    *,
    detail=None,
    extra: dict | None = None,
    compat_error_key: bool | None = None,
):
    """Build sanitized client JSON error payload correlated with request_id."""
    body: dict = {
        "success": False,
        "message": message,
        "request_id": get_request_id(),
    }
    if detail is not None:
        body["detail"] = detail
    if _resolve_compat_error_key(compat_error_key):
        body["error"] = message
    if extra:
        for key, value in extra.items():
            if key not in ("request_id",):
                body[key] = value
    return jsonify(body), status_code


def decode_id_or_abort(id_hash: str) -> int:
    """Decode signed ID hash or raise BadRequestError for the global handler."""
    try:
        return decode_id(id_hash)
    except ValueError as err:
        raise BadRequestError(
            "Invalid or tampered ID",
            internal_detail="decode_id rejected invalid or tampered hash",
            compat_error_key=False,
        ) from err


@contextmanager
def cleanup_files_on_error(saved_files: list[str]):
    """Delete newly written upload paths on any exception and re-raise."""
    try:
        yield
    except Exception:
        delete_files(saved_files)
        raise


def _safe_rollback() -> None:
    try:
        db.session.rollback()
    except Exception as rollback_err:
        log_structured_error(
            "Database rollback failed",
            status_code=500,
            error_type=type(rollback_err).__name__,
            exc=rollback_err,
            include_traceback=True,
        )


def register_jwt_error_handlers(jwt_manager) -> None:
    """Register unified 401 JWT handlers with request_id correlation and logging."""

    def _jwt_401(reason: str, log_detail: str):
        log_structured_error(
            reason,
            status_code=401,
            error_type="JWTAuthError",
            internal_detail=log_detail,
        )
        return error_response(reason, 401, compat_error_key=False)

    @jwt_manager.revoked_token_loader
    def _revoked_token_response(_jwt_header, jwt_payload):
        return _jwt_401(
            "Token tidak valid atau telah kedaluwarsa. Silakan login kembali.",
            f"revoked jti={jwt_payload.get('jti')}",
        )

    @jwt_manager.expired_token_loader
    def _expired_token_response(_jwt_header, jwt_payload):
        return _jwt_401(
            "Token telah kedaluwarsa. Silakan login kembali.",
            f"expired jti={jwt_payload.get('jti')}",
        )

    @jwt_manager.invalid_token_loader
    def _invalid_token_response(reason):
        return _jwt_401(
            "Token tidak valid atau telah kedaluwarsa. Silakan login kembali.",
            f"invalid token: {reason}",
        )

    @jwt_manager.unauthorized_loader
    def _missing_token_response(reason):
        return _jwt_401(
            "Token autentikasi diperlukan.",
            f"missing auth header: {reason}",
        )

    @jwt_manager.needs_fresh_token_loader
    def _fresh_token_required_response(_jwt_header, jwt_payload):
        return _jwt_401(
            "Diperlukan token login baru untuk aksi ini.",
            f"non-fresh jti={jwt_payload.get('jti')}",
        )


def register_error_handlers(app) -> None:
    """Register Request ID lifecycle hooks and centralized Flask error handlers."""

    @app.before_request
    def _assign_request_id():
        g.request_id = normalize_request_id(request.headers.get("X-Request-ID"))

    @app.after_request
    def _attach_request_id_header(response):
        response.headers["X-Request-ID"] = get_request_id()
        return response

    @app.errorhandler(AppError)
    def _handle_app_error(err: AppError):
        if err.status_code >= 500:
            _safe_rollback()
        underlying = err.__cause__ or err
        log_structured_error(
            err.message,
            status_code=err.status_code,
            error_type=type(underlying).__name__ if err.__cause__ else type(err).__name__,
            internal_detail=err.internal_detail or (str(err.detail) if err.detail is not None else None),
            exc=underlying,
            include_traceback=err.status_code >= 500,
        )
        return error_response(
            err.message,
            err.status_code,
            detail=err.detail,
            extra=err.extra,
            compat_error_key=err.compat_error_key,
        )

    @app.errorhandler(MarshmallowValidationError)
    def _handle_marshmallow_validation_error(err: MarshmallowValidationError):
        log_structured_error(
            "Validation failed",
            status_code=400,
            error_type="MarshmallowValidationError",
            internal_detail=err.messages,
        )
        return error_response("Validation failed", 400, detail=err.messages)

    @app.errorhandler(IntegrityError)
    def _handle_integrity_error(err: IntegrityError):
        _safe_rollback()
        orig = getattr(err, "orig", err)
        log_structured_error(
            "Database integrity constraint violated",
            status_code=409,
            error_type=type(err).__name__,
            internal_detail=str(orig),
            exc=err,
            include_traceback=False,
        )
        return error_response(
            "Data konflik atau sudah digunakan oleh pengguna lain.",
            409,
        )

    @app.errorhandler(RequestEntityTooLarge)
    def _handle_payload_too_large(err: RequestEntityTooLarge):
        msg = _HTTP_DEFAULT_MESSAGES[413]
        log_structured_error(
            msg,
            status_code=413,
            error_type=type(err).__name__,
            internal_detail=str(err),
        )
        return error_response(msg, 413)

    @app.errorhandler(HTTPException)
    def _handle_http_exception(err: HTTPException):
        status = int(err.code or 500)
        msg = _HTTP_DEFAULT_MESSAGES.get(status, "Permintaan tidak dapat diproses.")
        log_structured_error(
            msg,
            status_code=status,
            error_type=type(err).__name__,
            internal_detail=err.description,
            exc=err,
            include_traceback=status >= 500,
        )
        return error_response(msg, status)

    @app.errorhandler(Exception)
    def _handle_unexpected_exception(err: Exception):
        _safe_rollback()
        msg = "Terjadi kesalahan server."
        log_structured_error(
            msg,
            status_code=500,
            error_type=type(err).__name__,
            internal_detail=str(err),
            exc=err,
            include_traceback=True,
        )
        return error_response(msg, 500)
