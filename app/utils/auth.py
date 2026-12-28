import hashlib
import time
from datetime import timedelta
from functools import wraps

from flask import current_app
from flask_jwt_extended import get_jwt, verify_jwt_in_request

from app import extensions as ext
from app.utils.error_handler import error_response, get_request_id, log_structured_error


def _normalize_value(value) -> str | None:
    if value is None:
        return None
    normalized = str(value).strip().lower()
    return normalized or None


def _normalize_set(values) -> set[str]:
    out: set[str] = set()
    for val in values or ():
        norm = _normalize_value(val)
        if norm is not None:
            out.add(norm)
    return out


def validate_password_strength(password: str | None) -> tuple[bool, str | None]:
    """Validate password complexity (>= 8 chars, upper, lower, digit, and symbol)."""
    if not isinstance(password, str) or len(password) < 8:
        return (
            False,
            'Password minimal 8 karakter dan wajib mengandung huruf besar, huruf kecil, angka, dan simbol.',
        )
    has_upper = any(ch.isupper() for ch in password)
    has_lower = any(ch.islower() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    has_symbol = any(not ch.isalnum() and not ch.isspace() for ch in password)
    if not (has_upper and has_lower and has_digit and has_symbol):
        return (
            False,
            'Password minimal 8 karakter dan wajib mengandung huruf besar, huruf kecil, angka, dan simbol.',
        )
    return True, None


def jwt_blocklist_key(jti: str) -> str:
    return f'jwt_blocklist:{jti}'


def revoke_jwt_token(jti: str | None, exp_timestamp: int | float | None = None) -> bool:
    """Store JWT jti in Redis blocklist until token expiration (fail-open if Redis unavailable)."""
    if not jti:
        return False
    if ext.redis_client is None:
        current_app.logger.warning(
            'Redis client is not configured. JWT revocation skipped (fail-open). request_id=%s',
            get_request_id(),
        )
        return False

    if exp_timestamp is not None:
        ttl = max(1, int(float(exp_timestamp) - time.time()))
    else:
        expires = current_app.config.get('JWT_ACCESS_TOKEN_EXPIRES', timedelta(hours=12))
        ttl = max(1, int(expires.total_seconds()) if isinstance(expires, timedelta) else int(expires))

    try:
        ext.redis_client.setex(jwt_blocklist_key(str(jti)), ttl, '1')
        return True
    except Exception:
        current_app.logger.exception(
            'Failed to revoke JWT token in Redis (fail-open). request_id=%s',
            get_request_id(),
        )
        return False


def is_token_revoked(jti: str | None) -> bool:
    """Check whether a JWT jti has been revoked in Redis (fail-open if Redis unavailable)."""
    if not jti:
        return False
    if ext.redis_client is None:
        current_app.logger.warning(
            'Redis client is not configured. Token blocklist check bypassed (fail-open). request_id=%s',
            get_request_id(),
        )
        return False
    try:
        return bool(ext.redis_client.get(jwt_blocklist_key(str(jti))))
    except Exception:
        current_app.logger.exception(
            'Failed to query JWT blocklist in Redis (fail-open). request_id=%s',
            get_request_id(),
        )
        return False


def _verify_jwt_or_401(*, fresh=False, optional=False, refresh=False, locations=None, message=None):
    try:
        verify_jwt_in_request(fresh=fresh, optional=optional, refresh=refresh, locations=locations)
        return None
    except Exception as err:
        safe_msg = message or 'Token tidak valid atau telah kedaluwarsa. Silakan login kembali.'
        log_structured_error(
            safe_msg,
            status_code=401,
            error_type=type(err).__name__,
            internal_detail=str(err),
        )
        return error_response(safe_msg, 401, compat_error_key=False)


def jwt_required_custom(fn=None, *, fresh=False, optional=False, refresh=False, locations=None):
    def decorator(inner_fn):
        @wraps(inner_fn)
        def wrapper(*args, **kwargs):
            err = _verify_jwt_or_401(
                fresh=fresh,
                optional=optional,
                refresh=refresh,
                locations=locations,
            )
            if err is not None:
                return err
            return inner_fn(*args, **kwargs)

        return wrapper

    if fn:
        return decorator(fn)
    return decorator


def role_required(*roles):
    allowed_roles = _normalize_set(roles)

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            err = _verify_jwt_or_401(message='Token tidak valid atau telah kedaluwarsa.')
            if err is not None:
                return err

            claims = get_jwt()
            user_role = _normalize_value(claims.get('role'))

            if not user_role:
                msg = 'Klaim "role" tidak ditemukan di dalam token.'
                log_structured_error(msg, status_code=403, error_type='ForbiddenError', internal_detail='missing role claim')
                return error_response(msg, 403, compat_error_key=False)

            if user_role in allowed_roles:
                return f(*args, **kwargs)

            msg = f'Akses ditolak. Role yang dibutuhkan: {roles}.'
            log_structured_error(
                msg,
                status_code=403,
                error_type='ForbiddenError',
                internal_detail=f'role={user_role!r} not in {sorted(allowed_roles)}',
            )
            return error_response(msg, 403, compat_error_key=False)

        return decorated_function

    return decorator


def position_required(*positions):
    allowed_positions = _normalize_set(positions)

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            err = _verify_jwt_or_401(message='Token tidak valid atau telah kedaluwarsa.')
            if err is not None:
                return err

            claims = get_jwt()
            user_position = _normalize_value(claims.get('position'))

            if not user_position:
                msg = 'Klaim "position" tidak ditemukan di dalam token.'
                log_structured_error(msg, status_code=403, error_type='ForbiddenError', internal_detail='missing position claim')
                return error_response(msg, 403, compat_error_key=False)

            if user_position in allowed_positions:
                return f(*args, **kwargs)

            msg = f'Akses ditolak. Posisi yang dibutuhkan: {positions}.'
            log_structured_error(
                msg,
                status_code=403,
                error_type='ForbiddenError',
                internal_detail=f'position={user_position!r} not in {sorted(allowed_positions)}',
            )
            return error_response(msg, 403, compat_error_key=False)

        return decorated_function

    return decorator


def role_and_position_required(roles=None, positions=None):
    allowed_roles = _normalize_set(roles)
    allowed_positions = _normalize_set(positions)
    display_roles = sorted(list(set(roles or [])))
    display_positions = sorted(list(set(positions or [])))

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            err = _verify_jwt_or_401(message='Token tidak valid atau telah kedaluwarsa.')
            if err is not None:
                return err

            claims = get_jwt()
            user_role = _normalize_value(claims.get('role'))
            user_position = _normalize_value(claims.get('position'))

            allowed_by_role = user_role in allowed_roles if user_role is not None else False
            allowed_by_position = user_position in allowed_positions if user_position is not None else False

            if allowed_by_role and allowed_by_position:
                return f(*args, **kwargs)

            msg = (
                f'Akses ditolak. Butuh role salah satu dari {display_roles} '
                f'DAN position salah satu dari {display_positions}.'
            )
            log_structured_error(
                msg,
                status_code=403,
                error_type='ForbiddenError',
                internal_detail=f'role={user_role!r} position={user_position!r}',
            )
            return error_response(msg, 403, compat_error_key=False)

        return decorated_function

    return decorator


def role_or_position_required(roles=None, positions=None):
    allowed_roles = _normalize_set(roles)
    allowed_positions = _normalize_set(positions)
    display_roles = sorted(list(set(roles or [])))
    display_positions = sorted(list(set(positions or [])))

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            err = _verify_jwt_or_401(message='Token tidak valid atau telah kedaluwarsa.')
            if err is not None:
                return err

            claims = get_jwt()
            user_role = _normalize_value(claims.get('role'))
            user_position = _normalize_value(claims.get('position'))

            allowed_by_role = user_role in allowed_roles if user_role is not None else False
            allowed_by_position = user_position in allowed_positions if user_position is not None else False

            if allowed_by_role or allowed_by_position:
                return f(*args, **kwargs)

            msg = (
                f'Akses ditolak. Butuh role salah satu dari {display_roles} '
                f'ATAU position salah satu dari {display_positions}.'
            )
            log_structured_error(
                msg,
                status_code=403,
                error_type='ForbiddenError',
                internal_detail=f'role={user_role!r} position={user_position!r}',
            )
            return error_response(msg, 403, compat_error_key=False)

        return decorated_function

    return decorator


def token_key(token: str) -> str:
    hasing = hashlib.sha256(token.encode('utf-8')).hexdigest()
    return f'reset_password_token:{hasing}'
