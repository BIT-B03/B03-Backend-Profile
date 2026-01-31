from flask import request, jsonify, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from app.models.pelamar_model import Pelamar
from app.models.user_model import User
from app.extensions import db
from flask_jwt_extended import create_access_token
from app.utils.auth import token_key
import os
from app.schemas.auth_schema import (
    RegisterResponseSchema,
    LoginResponseSchema,
    LogoutResponseSchema,
    ForgotPasswordResponseSchema,
    VerifyTokenResponseSchema,
    ResetPasswordResponseSchema,
)
from app.models.setting_model import AppSetting
from app.utils.id_hash import encode_id
from app.utils.email_service import ConsoleEmailService, SMTPEmailService
from app import extensions as ext
import secrets
from app.utils.rate_limit import (
    get_client_ip,
    email_key_id,
    ip_key_id,
    allow_window,
    acquire_cooldown,
)

# Registration & Login existing controllers

def register_controller():
    name = request.form.get('name')
    username = request.form.get('username')
    password = request.form.get('password')
    confirm_password = request.form.get('confirm_password')
    generation = AppSetting.get('default_generation')
    email = request.form.get('email', f"{username}@community.com")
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
    if len(password) < 6:
        return jsonify({'error': 'Password minimal 6 karakter.'}), 400
    if not cv_file.filename.lower().endswith('.pdf'):
        return jsonify({'error': 'CV harus berupa file PDF.'}), 400

    filename = secure_filename(f"{username}_cv.pdf")
    cv_folder = os.path.join(current_app.static_folder, 'uploads', 'cv')
    os.makedirs(cv_folder, exist_ok=True)
    cv_path = os.path.join(cv_folder, filename)
    cv_file.save(cv_path)

    hashed_password = generate_password_hash(password)
    applicant = Pelamar(
        name=name,
        username=username,
        password=hashed_password,
        generation=generation,
        bio=bio,
        email=email,
        cv_file=cv_path,
        status='pending'
    )
    db.session.add(applicant)
    try:
        db.session.commit()
        payload = {
            'message': 'Pendaftaran berhasil! Menunggu konfirmasi admin.',
            'user_id': str(applicant.id),
            'hashed_id': encode_id(applicant.id)
        }
        data = RegisterResponseSchema().dump(payload)
        return jsonify(data), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Terjadi kesalahan: {e}'}), 500

def login_controller():
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No input data provided'}), 400
    username = data.get('username')
    password = data.get('password')
    if not username or not password:
        return jsonify({'error': 'Username dan password wajib diisi.'}), 400

    super_username = current_app.config.get('SUPERADMIN_USERNAME')
    super_password = current_app.config.get('SUPERADMIN_PASSWORD')
    if username == super_username and password == super_password:
        access_token = create_access_token(
            identity='Superuser',
            additional_claims={'role': 'superuser'}
        )
        payload = {
            'access_token': access_token,
            'user_id': 'superuser',
            'role': 'superuser',
            'name': current_app.config.get('SUPERADMIN_NAME'),
            'email': current_app.config.get('SUPERADMIN_EMAIL')
        }
        data = LoginResponseSchema().dump(payload)
        return jsonify(data)

    user = User.query.filter_by(username=username).first()
    if user and check_password_hash(user.password, password):
        claims = {
            'role': user.role,
            'position': user.position,
        }
        access_token = create_access_token(identity=str(user.id), additional_claims=claims)
        payload = {
            'access_token': access_token,
            'user_id': str(user.id),
            'role': user.role,
            'position': user.position,
            'name': user.name,
            'email': user.email,
        }
        data = LoginResponseSchema().dump(payload)
        return jsonify(data)
    else:
        return jsonify({'error': 'Username atau password salah.'}), 401

def logout_controller():
    payload = {'message': 'Anda berhasil logout.'}
    data = LogoutResponseSchema().dump(payload)
    return jsonify(data)

# Password Reset Flow

def _generate_secure_token() -> str:
    byte_len= current_app.config.get('PASSWORD_RESET_TOKEN_BYTES', 64)
    return secrets.token_urlsafe(byte_len)

def _build_reset_link(token: str) -> str:
    frontend_url = current_app.config.get('RESET_PASSWORD_FRONTEND_URL')
    if frontend_url:
        # Ensure no trailing spaces and append token as query param
        return f"{frontend_url}?token={token}"

    # Fallback to API base (configurable) or infer from request
    api_base = current_app.config.get('API_BASE_URL') or request.host_url.rstrip('/')
    return f"{api_base}/api/auth/verify-reset-token?token={token}"

def forgot_password_controller():
    data = request.get_json() or {}
    email = data.get('email')

    generic_message = 'Permintaan reset password telah kami terima. Silakan periksa email Anda dalam beberapa menit.'

    if not email or '@' not in email:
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

    k_ip = f"rl:fp:ip:{ip_id}"
    k_email = f"rl:fp:email:{email_id}"
    k_email_day = f"rl:fp:email:day:{email_id}"
    k_email_cool = f"rl:fp:cool:{email_id}"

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

    ok, ttl = allow_window(ext.redis_client, k_email_day, rl_cfg['per_email_daily_limit'], 86400)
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
            provider = current_app.config.get('EMAIL_SENDER', 'console').lower()
            if provider == 'smtp':
                SMTPEmailService().send_reset_password(email, reset_link)
            else:
                ConsoleEmailService().send_reset_password(email, reset_link)
        except Exception as e:
            current_app.logger.error('Failed to set token in Redis: %s', str(e))

    payload = {'message': generic_message}
    return jsonify(ForgotPasswordResponseSchema().dump(payload)), 200

def verify_reset_token_controller():
    token = request.args.get('token')
    if not token:
        return jsonify(VerifyTokenResponseSchema().dump({'valid': False, 'message': 'Token wajib disertakan.'})), 400

    if ext.redis_client is None:
        current_app.logger.warning('Redis client is not configured. Cannot verify tokens.')
        return jsonify(VerifyTokenResponseSchema().dump({'valid': False, 'message': 'Token tidak valid atau telah kedaluwarsa.'})), 400

    try:
        key = token_key(token)
        email = ext.redis_client.get(key)
        if not email:
            return jsonify(VerifyTokenResponseSchema().dump({'valid': False, 'message': 'Token tidak valid atau telah kedaluwarsa.'})), 400
        return jsonify(VerifyTokenResponseSchema().dump({'valid': True, 'message': 'Token valid.'})), 200
    except Exception as e:
        current_app.logger.error('Redis error verifying token: %s', str(e))
        return jsonify(VerifyTokenResponseSchema().dump({'valid': False, 'message': 'Terjadi kesalahan saat verifikasi token.'})), 500

def reset_password_controller():
    data = request.get_json() or {}
    token = data.get('token')
    new_password = data.get('new_password')

    if not token or not new_password:
        return jsonify({'error': 'Token dan password baru wajib diisi.'}), 400
    if len(new_password) < 6:
        return jsonify({'error': 'Password baru minimal 6 karakter.'}), 400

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
    except Exception as e:
        db.session.rollback()
        current_app.logger.error('Reset password error: %s', str(e))
        return jsonify({'error': 'Terjadi kesalahan saat reset password.'}), 500

def testsendemail_controller():
    data = request.get_json() or {}
    email = data.get('email')
    if not email or '@' not in email:
        payload = {'message': 'Permintaan reset password telah kami terima. Silakan periksa email Anda dalam beberapa menit.'}
        return jsonify(payload), 200

    # Apply light rate limiting to avoid abuse
    if ext.redis_client is not None:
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

        k_ip = f"rl:fp:ip:{ip_id}"
        k_email = f"rl:fp:email:{email_id}"
        k_email_day = f"rl:fp:email:day:{email_id}"
        k_email_cool = f"rl:fp:cool:{email_id}"

        ok, ttl = acquire_cooldown(ext.redis_client, k_email_cool, rl_cfg['cooldown_seconds'])
        if not ok:
            return jsonify({'message': f'Terlalu sering meminta reset. Coba lagi dalam {ttl} detik.'}), 429

        ok, ttl = allow_window(ext.redis_client, k_ip, rl_cfg['per_ip_limit'], rl_cfg['per_ip_window'])
        if not ok:
            return jsonify({'message': f'Terlalu banyak permintaan dari IP Anda. Coba lagi dalam {ttl} detik.'}), 429

        ok, ttl = allow_window(ext.redis_client, k_email, rl_cfg['per_email_limit'], rl_cfg['per_email_window'])
        if not ok:
            return jsonify({'message': f'Terlalu banyak permintaan reset untuk email ini. Coba lagi dalam {ttl} detik.'}), 429

        ok, ttl = allow_window(ext.redis_client, k_email_day, rl_cfg['per_email_daily_limit'], 86400)
        if not ok:
            return jsonify({'message': 'Batas harian permintaan reset untuk email ini telah tercapai. Coba lagi besok.'}), 429

    token = _generate_secure_token()
    reset_link = _build_reset_link(token)

    try:
        SMTPEmailService().send_reset_password(email, reset_link)
    except Exception:
        current_app.logger.error('Test SMTP send failed')
    payload = {'message': 'Jika email terdaftar, kami telah mengirimkan instruksi reset password.'}
    return jsonify(payload), 200
