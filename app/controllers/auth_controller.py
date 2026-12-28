import hmac
import html as html_lib
import os
import secrets
import uuid

from flask import Response, current_app, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from app import extensions as ext
from app.extensions import db
from app.models.pelamar_model import Pelamar
from app.models.setting_model import AppSetting
from app.models.user_model import User
from app.schemas.auth_schema import (
    ForgotPasswordResponseSchema,
    LoginResponseSchema,
    LogoutResponseSchema,
    RegisterResponseSchema,
    ResetPasswordResponseSchema,
)
from app.utils.auth import revoke_jwt_token, token_key, validate_password_strength
from app.utils.email_service import (
    compose_application_accepted_email,
    compose_application_rejected_email,
    compose_reset_password_email,
    get_email_service,
)
from app.utils.error_handler import (
    BadRequestError,
    InternalServerError,
    NotFoundError,
    RateLimitError,
    ServiceUnavailableError,
    UnauthorizedError,
    ValidationError,
    cleanup_files_on_error,
    get_request_id,
)
from app.utils.id_hash import encode_id
from app.utils.rate_limit import (
    acquire_cooldown,
    allow_window,
    email_key_id,
    get_client_ip,
    ip_key_id,
)


def _enforce_ip_rate_limit(
    scope: str,
    limit_key: str,
    window_key: str,
    default_limit: int,
    default_window: int,
) -> None:
    if ext.redis_client is None:
        return
    limit = int(current_app.config.get(limit_key, default_limit))
    window = int(current_app.config.get(window_key, default_window))
    client_ip = get_client_ip(request)
    key = f'rl:{scope}:ip:{ip_key_id(client_ip)}'
    ok, ttl = allow_window(ext.redis_client, key, limit, window)
    if not ok:
        raise RateLimitError(
            f'Terlalu banyak permintaan dari IP Anda. Coba lagi dalam {ttl} detik.',
            internal_detail=f'rate limit exceeded scope={scope}',
            compat_error_key=True,
        )


def _is_valid_pdf_upload(file_storage) -> bool:
    raw_name = getattr(file_storage, 'filename', '') or ''
    if not raw_name.lower().endswith('.pdf'):
        return False
    stream = getattr(file_storage, 'stream', None)
    if stream is None:
        return False
    try:
        pos = stream.tell()
        header = stream.read(5)
        stream.seek(pos)
    except OSError:
        current_app.logger.warning(
            'Failed reading uploaded PDF stream header request_id=%s',
            get_request_id(),
            exc_info=True,
        )
        return False
    return header == b'%PDF-'


# Registration & Login controllers


def register_controller():
    _enforce_ip_rate_limit(
        'register',
        'AUTH_REGISTER_PER_IP_LIMIT',
        'AUTH_REGISTER_PER_IP_WINDOW',
        5,
        900,
    )

    name = request.form.get('name')
    username = request.form.get('username')
    password = request.form.get('password')
    confirm_password = request.form.get('confirm_password')
    generation = AppSetting.get('default_generation')
    email = request.form.get('email') or (f'{username}@community.com' if username else None)
    bio = request.form.get('bio')
    cv_file = request.files.get('cv_file')

    if not all([name, username, password, confirm_password, cv_file]):
        raise BadRequestError('Semua field dan file CV wajib diisi.', compat_error_key=True)
    if 'generation' in request.form:
        raise BadRequestError('Field generation tidak diizinkan. Generation diatur oleh admin.', compat_error_key=True)
    if not generation:
        raise BadRequestError('Generation belum diset oleh admin. Silakan hubungi admin.', compat_error_key=True)
    if Pelamar.query.filter_by(username=username).first() or User.query.filter_by(username=username).first():
        raise ValidationError('Username sudah digunakan.', compat_error_key=True)
    if Pelamar.query.filter_by(email=email).first() or User.query.filter_by(email=email).first():
        raise ValidationError('Email sudah digunakan.', compat_error_key=True)
    if password != confirm_password:
        raise ValidationError('Password tidak cocok.', compat_error_key=True)

    pw_ok, pw_error = validate_password_strength(password)
    if not pw_ok:
        raise ValidationError(pw_error, compat_error_key=True)

    if not _is_valid_pdf_upload(cv_file):
        raise ValidationError('CV harus berupa file PDF yang valid.', compat_error_key=True)

    safe_user = secure_filename(username) or 'applicant'
    filename = secure_filename(f'{safe_user}_{uuid.uuid4().hex}_cv.pdf')
    cv_folder = os.path.realpath(os.path.join(current_app.static_folder, 'uploads', 'cv'))
    os.makedirs(cv_folder, exist_ok=True)
    cv_path = os.path.realpath(os.path.join(cv_folder, filename))
    if os.path.commonpath([cv_path, cv_folder]) != cv_folder:
        raise ValidationError('Nama file CV tidak valid.', compat_error_key=True)

    cv_file.save(cv_path)

    with cleanup_files_on_error([cv_path]):
        hashed_password = generate_password_hash(password)
        applicant = Pelamar(
            name=name,
            username=username,
            password=hashed_password,
            generation=generation,
            bio=bio,
            email=email,
            cv_file=filename,
            status='pending',
        )
        db.session.add(applicant)
        db.session.commit()

    payload = {
        'message': 'Pendaftaran berhasil! Menunggu konfirmasi admin.',
        'user_id': applicant.id,  # deprecated: prefer hashed_id
        'hashed_id': encode_id(applicant.id),
    }
    return jsonify(RegisterResponseSchema().dump(payload)), 201


def login_controller():
    _enforce_ip_rate_limit(
        'login',
        'AUTH_LOGIN_PER_IP_LIMIT',
        'AUTH_LOGIN_PER_IP_WINDOW',
        10,
        900,
    )

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        raise BadRequestError('No input data provided', compat_error_key=True)
    username = data.get('username')
    password = data.get('password')
    if not isinstance(username, str) or not isinstance(password, str) or not username or not password:
        raise BadRequestError('Username dan password wajib diisi.', compat_error_key=True)

    super_username = current_app.config.get('SUPERADMIN_USERNAME')
    super_password = current_app.config.get('SUPERADMIN_PASSWORD')
    if (
        isinstance(super_username, str)
        and isinstance(super_password, str)
        and super_username
        and super_password
        and hmac.compare_digest(username.encode('utf-8'), super_username.encode('utf-8'))
        and hmac.compare_digest(password.encode('utf-8'), super_password.encode('utf-8'))
    ):
        access_token = create_access_token(
            identity='Superuser',
            additional_claims={'role': 'superuser'},
        )
        payload = {
            'access_token': access_token,
            'user_id': None,
            'hashed_id': None,
            'role': 'superuser',
            'name': current_app.config.get('SUPERADMIN_NAME'),
            'email': current_app.config.get('SUPERADMIN_EMAIL'),
        }
        return jsonify(LoginResponseSchema().dump(payload))

    user = User.query.filter_by(username=username).first()
    if user and check_password_hash(user.password, password):
        claims = {
            'role': user.role,
            'position': user.position,
        }
        access_token = create_access_token(identity=str(user.id), additional_claims=claims)
        payload = {
            'access_token': access_token,
            'user_id': user.id,  # deprecated: prefer hashed_id
            'hashed_id': encode_id(user.id),
            'role': user.role,
            'position': user.position,
            'name': user.name,
            'email': user.email,
        }
        return jsonify(LoginResponseSchema().dump(payload))
    raise UnauthorizedError(
        'Username atau password salah.',
        internal_detail='invalid login credentials',
        compat_error_key=True,
    )


def logout_controller():
    claims = get_jwt()
    revoke_jwt_token(claims.get('jti'), claims.get('exp'))
    payload = {'message': 'Anda berhasil logout.'}
    return jsonify(LogoutResponseSchema().dump(payload))


# Password Reset Flow


def _generate_secure_token() -> str:
    byte_len = current_app.config.get('PASSWORD_RESET_TOKEN_BYTES', 64)
    return secrets.token_urlsafe(byte_len)


def _build_reset_link(token: str) -> str:
    frontend_url = current_app.config.get('RESET_PASSWORD_FRONTEND_URL')
    if frontend_url:
        return f'{frontend_url}?token={token}'

    api_base = current_app.config.get('API_BASE_URL') or request.host_url.rstrip('/')
    return f'{api_base}/api/auth/verify-reset-token?token={token}'


def forgot_password_controller():
    data = request.get_json(silent=True) or {}
    email = data.get('email') if isinstance(data, dict) else None

    generic_message = (
        'Permintaan reset password telah kami terima. Silakan periksa email Anda dalam beberapa menit.'
    )

    if not isinstance(email, str) or '@' not in email:
        return jsonify(ForgotPasswordResponseSchema().dump({'message': generic_message})), 200

    if ext.redis_client is None:
        current_app.logger.warning(
            'Redis client is not configured. Reset password flow cannot store tokens. request_id=%s',
            get_request_id(),
        )
        return jsonify(ForgotPasswordResponseSchema().dump({'message': generic_message})), 200

    # Rate limit and resend cooldown checks (before user lookup to keep anti-enumeration)
    rl_cfg = {
        'per_ip_limit': int(current_app.config.get('FP_PER_IP_LIMIT', 10)),
        'per_ip_window': int(current_app.config.get('FP_PER_IP_WINDOW', 900)),
        'per_email_limit': int(current_app.config.get('FP_PER_EMAIL_LIMIT', 3)),
        'per_email_window': int(current_app.config.get('FP_PER_EMAIL_WINDOW', 900)),
        'per_email_daily_limit': int(current_app.config.get('FP_PER_EMAIL_DAILY_LIMIT', 10)),
        'cooldown_seconds': int(current_app.config.get('FP_EMAIL_COOLDOWN_SECONDS', 60)),
    }

    client_ip = get_client_ip(request)
    ip_id = ip_key_id(client_ip)
    email_id = email_key_id(email)

    k_ip = f'rl:fp:ip:{ip_id}'
    k_email = f'rl:fp:email:{email_id}'
    k_email_day = f'rl:fp:email:day:{email_id}'
    k_email_cool = f'rl:fp:cool:{email_id}'

    ok, ttl = acquire_cooldown(ext.redis_client, k_email_cool, rl_cfg['cooldown_seconds'])
    if not ok:
        raise RateLimitError(
            f'Terlalu sering meminta reset. Coba lagi dalam {ttl} detik.',
            compat_error_key=False,
        )

    ok, ttl = allow_window(ext.redis_client, k_ip, rl_cfg['per_ip_limit'], rl_cfg['per_ip_window'])
    if not ok:
        raise RateLimitError(
            f'Terlalu banyak permintaan dari IP Anda. Coba lagi dalam {ttl} detik.',
            compat_error_key=False,
        )

    ok, ttl = allow_window(ext.redis_client, k_email, rl_cfg['per_email_limit'], rl_cfg['per_email_window'])
    if not ok:
        raise RateLimitError(
            f'Terlalu banyak permintaan reset untuk email ini. Coba lagi dalam {ttl} detik.',
            compat_error_key=False,
        )

    ok, _ttl = allow_window(ext.redis_client, k_email_day, rl_cfg['per_email_daily_limit'], 86400)
    if not ok:
        raise RateLimitError(
            'Batas harian permintaan reset untuk email ini telah tercapai. Coba lagi besok.',
            compat_error_key=False,
        )

    user = User.query.filter_by(email=email).first()
    if user:
        token = _generate_secure_token()
        key = token_key(token)
        try:
            ttl = current_app.config.get('PASSWORD_RESET_TOKEN_TTL', 900)
            ext.redis_client.setex(key, ttl, email)
            reset_link = _build_reset_link(token)
            get_email_service().send_reset_password(email, reset_link)
        except Exception:
            current_app.logger.exception(
                'Failed to process password reset token or email request_id=%s',
                get_request_id(),
            )

    return jsonify(ForgotPasswordResponseSchema().dump({'message': generic_message})), 200


def verify_reset_token_controller():
    _enforce_ip_rate_limit(
        'verify_reset_token',
        'AUTH_VERIFY_TOKEN_PER_IP_LIMIT',
        'AUTH_VERIFY_TOKEN_PER_IP_WINDOW',
        20,
        900,
    )

    token = request.args.get('token')
    if not token:
        raise BadRequestError(
            'Token wajib disertakan.',
            extra={'valid': False},
            compat_error_key=False,
        )

    if ext.redis_client is None:
        current_app.logger.warning(
            'Redis client is not configured. Cannot verify tokens. request_id=%s',
            get_request_id(),
        )
        raise BadRequestError(
            'Token tidak valid atau telah kedaluwarsa.',
            extra={'valid': False},
            compat_error_key=False,
        )

    try:
        email = ext.redis_client.get(token_key(token))
    except Exception as err:
        raise InternalServerError(
            'Terjadi kesalahan saat verifikasi token.',
            internal_detail='redis error during token verification',
            extra={'valid': False},
            compat_error_key=False,
        ) from err

    if not email:
        raise BadRequestError(
            'Token tidak valid atau telah kedaluwarsa.',
            extra={'valid': False},
            compat_error_key=False,
        )

    return jsonify({'valid': True, 'message': 'Token valid.'}), 200


def reset_password_controller():
    _enforce_ip_rate_limit(
        'reset_password',
        'AUTH_RESET_PASSWORD_PER_IP_LIMIT',
        'AUTH_RESET_PASSWORD_PER_IP_WINDOW',
        10,
        900,
    )

    data = request.get_json(silent=True) or {}
    token = data.get('token') if isinstance(data, dict) else None
    new_password = data.get('new_password') if isinstance(data, dict) else None

    if not isinstance(token, str) or not isinstance(new_password, str) or not token or not new_password:
        raise BadRequestError('Token dan password baru wajib diisi.', compat_error_key=True)

    pw_ok, pw_error = validate_password_strength(new_password)
    if not pw_ok:
        raise ValidationError(pw_error, compat_error_key=True)

    if ext.redis_client is None:
        current_app.logger.warning(
            'Redis client is not configured. Cannot perform reset. request_id=%s',
            get_request_id(),
        )
        raise ServiceUnavailableError('Reset password tidak tersedia saat ini.', compat_error_key=True)

    key = token_key(token)
    email_bytes = ext.redis_client.get(key)
    if not email_bytes:
        raise BadRequestError('Token tidak valid atau telah kedaluwarsa.', compat_error_key=True)
    email = email_bytes.decode('utf-8') if isinstance(email_bytes, (bytes, bytearray)) else str(email_bytes)

    user = User.query.filter_by(email=email).first()
    if not user:
        ext.redis_client.delete(key)
        raise BadRequestError('Token tidak valid.', compat_error_key=True)

    user.password = generate_password_hash(new_password)
    db.session.add(user)
    db.session.commit()

    ext.redis_client.delete(key)

    return jsonify(ResetPasswordResponseSchema().dump({'message': 'Password berhasil direset.'})), 200


def preview_email_controller():
    if not (current_app.debug or current_app.config.get('ENABLE_EMAIL_DEBUG_ROUTES')):
        raise NotFoundError('Resource yang diminta tidak ditemukan.')

    kind = (request.args.get('type') or 'reset').strip().lower()
    fmt = (request.args.get('format') or 'html').strip().lower()

    name = (request.args.get('name') or 'Pengguna').strip()
    reason = (request.args.get('reason') or '').strip() or None

    if kind == 'reset':
        token = _generate_secure_token()
        link = _build_reset_link(token)
        subject, text, html_body = compose_reset_password_email(link)
    elif kind == 'accepted':
        subject, text, html_body = compose_application_accepted_email(name)
    elif kind == 'rejected':
        subject, text, html_body = compose_application_rejected_email(name, reason)
    else:
        raise BadRequestError(
            'Invalid type',
            extra={'allowed': ['reset', 'accepted', 'rejected']},
            compat_error_key=True,
        )

    if fmt == 'text':
        return Response(text, mimetype='text/plain')

    safe_subject = html_lib.escape(subject, quote=True)
    preview = (
        "<div style='max-width:720px;margin:16px auto;font-family:ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,Arial;'>"
        "<div style='color:#111827;font-weight:700;font-size:14px;margin:0 0 10px 0;'>Email Preview</div>"
        f"<div style='color:#374151;font-size:13px;margin:0 0 14px 0;'><b>Subject:</b> {safe_subject}</div>"
        '</div>'
        + html_body
    )
    return Response(preview, mimetype='text/html')

