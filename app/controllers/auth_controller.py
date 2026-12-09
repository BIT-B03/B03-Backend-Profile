import hmac
import html as html_lib
import os
import secrets
import uuid

from flask import Response, abort, current_app, jsonify, request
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
    VerifyTokenResponseSchema,
)
from app.utils.auth import revoke_jwt_token, token_key, validate_password_strength
from app.utils.email_service import (
    compose_application_accepted_email,
    compose_application_rejected_email,
    compose_reset_password_email,
    get_email_service,
)
from app.utils.file_ops import delete_files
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
):
    if ext.redis_client is None:
        return None
    limit = int(current_app.config.get(limit_key, default_limit))
    window = int(current_app.config.get(window_key, default_window))
    client_ip = get_client_ip(request)
    key = f'rl:{scope}:ip:{ip_key_id(client_ip)}'
    ok, ttl = allow_window(ext.redis_client, key, limit, window)
    if not ok:
        msg = f'Terlalu banyak permintaan dari IP Anda. Coba lagi dalam {ttl} detik.'
        return jsonify({'error': msg, 'message': msg}), 429
    return None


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
    except Exception:
        return False
    return header == b'%PDF-'


# Registration & Login controllers


def register_controller():
    rate_limited = _enforce_ip_rate_limit(
        'register',
        'AUTH_REGISTER_PER_IP_LIMIT',
        'AUTH_REGISTER_PER_IP_WINDOW',
        5,
        900,
    )
    if rate_limited is not None:
        return rate_limited

    name = request.form.get('name')
    username = request.form.get('username')
    password = request.form.get('password')
    confirm_password = request.form.get('confirm_password')
    generation = AppSetting.get('default_generation')
    email = request.form.get('email') or (f'{username}@community.com' if username else None)
    bio = request.form.get('bio')
    cv_file = request.files.get('cv_file')

    if not all([name, username, password, confirm_password, cv_file]):
        return jsonify({'error': 'Semua field dan file CV wajib diisi.'}), 400
    if 'generation' in request.form:
        return jsonify({'error': 'Field generation tidak diizinkan. Generation diatur oleh admin.'}), 400
    if not generation:
        return jsonify({'error': 'Generation belum diset oleh admin. Silakan hubungi admin.'}), 400
    if Pelamar.query.filter_by(username=username).first() or User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username sudah digunakan.'}), 400
    if Pelamar.query.filter_by(email=email).first() or User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email sudah digunakan.'}), 400
    if password != confirm_password:
        return jsonify({'error': 'Password tidak cocok.'}), 400

    pw_ok, pw_error = validate_password_strength(password)
    if not pw_ok:
        return jsonify({'error': pw_error}), 400

    if not _is_valid_pdf_upload(cv_file):
        return jsonify({'error': 'CV harus berupa file PDF yang valid.'}), 400

    safe_user = secure_filename(username) or 'applicant'
    filename = secure_filename(f'{safe_user}_{uuid.uuid4().hex}_cv.pdf')
    cv_folder = os.path.realpath(os.path.join(current_app.static_folder, 'uploads', 'cv'))
    os.makedirs(cv_folder, exist_ok=True)
    cv_path = os.path.realpath(os.path.join(cv_folder, filename))
    if os.path.commonpath([cv_path, cv_folder]) != cv_folder:
        return jsonify({'error': 'Nama file CV tidak valid.'}), 400

    cv_file.save(cv_path)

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
    try:
        db.session.commit()
        payload = {
            'message': 'Pendaftaran berhasil! Menunggu konfirmasi admin.',
            'user_id': applicant.id,  # deprecated: prefer hashed_id
            'hashed_id': encode_id(applicant.id),
        }
        data = RegisterResponseSchema().dump(payload)
        return jsonify(data), 201
    except Exception:
        db.session.rollback()
        delete_files([cv_path])
        current_app.logger.exception('Registration commit failed')
        return jsonify({'error': 'Terjadi kesalahan saat memproses pendaftaran.'}), 500


def login_controller():
    rate_limited = _enforce_ip_rate_limit(
        'login',
        'AUTH_LOGIN_PER_IP_LIMIT',
        'AUTH_LOGIN_PER_IP_WINDOW',
        10,
        900,
    )
    if rate_limited is not None:
        return rate_limited

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return jsonify({'error': 'No input data provided'}), 400
    username = data.get('username')
    password = data.get('password')
    if not isinstance(username, str) or not isinstance(password, str) or not username or not password:
        return jsonify({'error': 'Username dan password wajib diisi.'}), 400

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
    return jsonify({'error': 'Username atau password salah.'}), 401


def logout_controller():
    claims = get_jwt()
    revoke_jwt_token(claims.get('jti'), claims.get('exp'))
    payload = {'message': 'Anda berhasil logout.'}
    data = LogoutResponseSchema().dump(payload)
    return jsonify(data)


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
        payload = {'message': generic_message}
        return jsonify(ForgotPasswordResponseSchema().dump(payload)), 200

    if ext.redis_client is None:
        current_app.logger.warning('Redis client is not configured. Reset password flow cannot store tokens.')
        payload = {'message': generic_message}
        return jsonify(ForgotPasswordResponseSchema().dump(payload)), 200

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
        msg = f'Terlalu sering meminta reset. Coba lagi dalam {ttl} detik.'
        return jsonify(ForgotPasswordResponseSchema().dump({'message': msg})), 429

    ok, ttl = allow_window(ext.redis_client, k_ip, rl_cfg['per_ip_limit'], rl_cfg['per_ip_window'])
    if not ok:
        msg = f'Terlalu banyak permintaan dari IP Anda. Coba lagi dalam {ttl} detik.'
        return jsonify(ForgotPasswordResponseSchema().dump({'message': msg})), 429

    ok, ttl = allow_window(ext.redis_client, k_email, rl_cfg['per_email_limit'], rl_cfg['per_email_window'])
    if not ok:
        msg = f'Terlalu banyak permintaan reset untuk email ini. Coba lagi dalam {ttl} detik.'
        return jsonify(ForgotPasswordResponseSchema().dump({'message': msg})), 429

    ok, _ttl = allow_window(ext.redis_client, k_email_day, rl_cfg['per_email_daily_limit'], 86400)
    if not ok:
        msg = 'Batas harian permintaan reset untuk email ini telah tercapai. Coba lagi besok.'
        return jsonify(ForgotPasswordResponseSchema().dump({'message': msg})), 429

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
            current_app.logger.exception('Failed to process password reset token or email')

    payload = {'message': generic_message}
    return jsonify(ForgotPasswordResponseSchema().dump(payload)), 200


def verify_reset_token_controller():
    rate_limited = _enforce_ip_rate_limit(
        'verify_reset_token',
        'AUTH_VERIFY_TOKEN_PER_IP_LIMIT',
        'AUTH_VERIFY_TOKEN_PER_IP_WINDOW',
        20,
        900,
    )
    if rate_limited is not None:
        return rate_limited

    token = request.args.get('token')
    if not token:
        return jsonify(VerifyTokenResponseSchema().dump({'valid': False, 'message': 'Token wajib disertakan.'})), 400

    if ext.redis_client is None:
        current_app.logger.warning('Redis client is not configured. Cannot verify tokens.')
        return jsonify(
            VerifyTokenResponseSchema().dump({'valid': False, 'message': 'Token tidak valid atau telah kedaluwarsa.'})
        ), 400

    try:
        key = token_key(token)
        email = ext.redis_client.get(key)
        if not email:
            return jsonify(
                VerifyTokenResponseSchema().dump(
                    {'valid': False, 'message': 'Token tidak valid atau telah kedaluwarsa.'}
                )
            ), 400
        return jsonify(VerifyTokenResponseSchema().dump({'valid': True, 'message': 'Token valid.'})), 200
    except Exception:
        current_app.logger.exception('Redis error verifying token')
        return jsonify(
            VerifyTokenResponseSchema().dump({'valid': False, 'message': 'Terjadi kesalahan saat verifikasi token.'})
        ), 500


def reset_password_controller():
    rate_limited = _enforce_ip_rate_limit(
        'reset_password',
        'AUTH_RESET_PASSWORD_PER_IP_LIMIT',
        'AUTH_RESET_PASSWORD_PER_IP_WINDOW',
        10,
        900,
    )
    if rate_limited is not None:
        return rate_limited

    data = request.get_json(silent=True) or {}
    token = data.get('token') if isinstance(data, dict) else None
    new_password = data.get('new_password') if isinstance(data, dict) else None

    if not isinstance(token, str) or not isinstance(new_password, str) or not token or not new_password:
        return jsonify({'error': 'Token dan password baru wajib diisi.'}), 400

    pw_ok, pw_error = validate_password_strength(new_password)
    if not pw_ok:
        return jsonify({'error': pw_error}), 400

    if ext.redis_client is None:
        current_app.logger.warning('Redis client is not configured. Cannot perform reset.')
        return jsonify({'error': 'Reset password tidak tersedia saat ini.'}), 503

    try:
        key = token_key(token)
        email_bytes = ext.redis_client.get(key)
        if not email_bytes:
            return jsonify({'error': 'Token tidak valid atau telah kedaluwarsa.'}), 400
        email = email_bytes.decode('utf-8') if isinstance(email_bytes, (bytes, bytearray)) else str(email_bytes)

        user = User.query.filter_by(email=email).first()
        if not user:
            ext.redis_client.delete(key)
            return jsonify({'error': 'Token tidak valid.'}), 400

        user.password = generate_password_hash(new_password)
        db.session.add(user)
        db.session.commit()

        ext.redis_client.delete(key)

        payload = {'message': 'Password berhasil direset.'}
        return jsonify(ResetPasswordResponseSchema().dump(payload)), 200
    except Exception:
        db.session.rollback()
        current_app.logger.exception('Reset password error')
        return jsonify({'error': 'Terjadi kesalahan saat reset password.'}), 500


def preview_email_controller():
    if not (current_app.debug or current_app.config.get('ENABLE_EMAIL_DEBUG_ROUTES')):
        abort(404)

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
        return jsonify({'error': 'Invalid type', 'allowed': ['reset', 'accepted', 'rejected']}), 400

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
