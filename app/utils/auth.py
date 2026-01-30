from functools import wraps
from flask import jsonify
from flask_jwt_extended import verify_jwt_in_request, get_jwt
import hashlib

def jwt_required_custom(fn=None, *, fresh=False, optional=False, refresh=False, locations=None):
    def decorator(inner_fn):
        @wraps(inner_fn)
        def wrapper(*args, **kwargs):
            try:
                verify_jwt_in_request(fresh=fresh, optional=optional, refresh=refresh, locations=locations)
            except Exception as e:
                return jsonify({"success": False, "message": "Token tidak valid atau telah kedaluwarsa. Silakan login kembali.", "error": str(e)}), 401
            return inner_fn(*args, **kwargs)
        return wrapper
    if fn:
        return decorator(fn)
    return decorator

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                verify_jwt_in_request()
            except Exception as e:
                 return jsonify({"success": False, "message": "Token tidak valid atau telah kedaluwarsa.", "error": str(e)}), 401
            
            claims = get_jwt()
            user_role = claims.get('role')

            if not user_role:
                return jsonify({'success': False, 'message': 'Klaim "role" tidak ditemukan di dalam token.'}), 403
            
            if user_role in roles:
                return f(*args, **kwargs)
            
            return jsonify({'success': False, 'message': f'Akses ditolak. Role yang dibutuhkan: {roles}.'}), 403
        return decorated_function
    return decorator

def position_required(*positions):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                verify_jwt_in_request()
            except Exception as e:
                return jsonify({"success": False, "message": "Token tidak valid atau telah kedaluwarsa.", "error": str(e)}), 401

            claims = get_jwt()
            user_position = claims.get('position')

            if not user_position:
                return jsonify({'success': False, 'message': 'Klaim "position" tidak ditemukan di dalam token.'}), 403

            if user_position in positions:
                return f(*args, **kwargs)

            return jsonify({'success': False, 'message': f'Akses ditolak. Posisi yang dibutuhkan: {positions}.'}), 403
        return decorated_function
    return decorator

def role_and_position_required(roles=None, positions=None):
    roles = set(roles or [])
    positions = set(positions or [])

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                verify_jwt_in_request()
            except Exception as e:
                return jsonify({"success": False, "message": "Token tidak valid atau telah kedaluwarsa.", "error": str(e)}), 401

            claims = get_jwt()
            user_role = claims.get('role')
            user_position = claims.get('position')

            allowed_by_role = user_role in roles if user_role is not None else False
            allowed_by_position = user_position in positions if user_position is not None else False

            if allowed_by_role and allowed_by_position:
                return f(*args, **kwargs)

            return jsonify({
                'success': False,
                'message': (
                    f'Akses ditolak. Butuh role salah satu dari {sorted(list(roles))} '
                    f'DAN position salah satu dari {sorted(list(positions))}.'
                )
            }), 403
        return decorated_function
    return decorator

def role_or_position_required(roles=None, positions=None):
    roles = set(roles or [])
    positions = set(positions or [])

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                verify_jwt_in_request()
            except Exception as e:
                return jsonify({"success": False, "message": "Token tidak valid atau telah kedaluwarsa.", "error": str(e)}), 401

            claims = get_jwt()
            user_role = claims.get('role')
            user_position = claims.get('position')

            allowed_by_role = user_role in roles if user_role is not None else False
            allowed_by_position = user_position in positions if user_position is not None else False

            if allowed_by_role or allowed_by_position:
                return f(*args, **kwargs)

            return jsonify({
                'success': False,
                'message': (
                    f'Akses ditolak. Butuh role salah satu dari {sorted(list(roles))} '
                    f'ATAU position salah satu dari {sorted(list(positions))}.'
                )
            }), 403
        return decorated_function
    return decorator

def token_key(token: str) -> str:
    hasing = hashlib.sha256(token.encode('utf-8')).hexdigest()
    return f"reset_password_token:{hasing}"
