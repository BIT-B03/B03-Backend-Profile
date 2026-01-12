from functools import wraps
from flask import jsonify
from flask_jwt_extended import verify_jwt_in_request, get_jwt

def jwt_required_custom(fn=None, *, fresh=False, optional=False, refresh=False, locations=None):
    """
    Decorator kustom untuk memverifikasi JWT. 
    Memberikan pesan error yang lebih spesifik jika token tidak valid atau hilang.
    """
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
    """
    Decorator untuk memastikan hanya role pengguna tertentu yang dapat mengakses endpoint.
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Memastikan token ada dan valid terlebih dahulu
            try:
                verify_jwt_in_request()
            except Exception as e:
                 return jsonify({"success": False, "message": "Token tidak valid atau telah kedaluwarsa.", "error": str(e)}), 401
            
            claims = get_jwt()
            user_role = claims.get('role')

            if not user_role:
                return jsonify({'success': False, 'message': 'Klaim "role" tidak ditemukan di dalam token.'}), 403
            
            # Hanya role yang disebutkan yang bisa akses
            if user_role in roles:
                return f(*args, **kwargs)
            
            return jsonify({'success': False, 'message': f'Akses ditolak. Role yang dibutuhkan: {roles}.'}), 403
        return decorated_function
    return decorator

def position_required(*positions):
    """
    Decorator untuk memastikan hanya posisi tertentu yang dapat mengakses endpoint.
    Memeriksa klaim JWT "position".
    """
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
    """
    Validator akses ketat: izinkan HANYA jika ROLE termasuk `roles` DAN POSITION termasuk `positions`.
    Cocok untuk aksi yang perlu hak global dan peran fungsional sekaligus.
    """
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
    """
    Validator akses fleksibel: izinkan jika ROLE termasuk `roles` ATAU POSITION termasuk `positions`.
    Cocok untuk aksi yang perlu hak global atau peran fungsional.
    """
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

