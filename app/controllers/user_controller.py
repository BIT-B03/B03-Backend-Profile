from flask import jsonify, request
from app.models.user_model import User
from app.extensions import db
from sqlalchemy.orm import joinedload

# [READ] All Users
def get_all_users_controller():
    try:
        if request.method != 'GET':
            return jsonify({"message": "Method Not Allowed"}), 405

        users = User.query.options(joinedload(User.sosmed)).order_by(User.id.desc()).all()

        if not users:
            return jsonify({"message": "Tidak ada data user yang ditemukan"}), 404

        return jsonify({
            "message": "Data user berhasil diambil",
            "count": len(users),
            "data": [
                {
                    'id': u.id,
                    'name': u.name,
                    'username': u.username,
                    'email': u.email,
                    'generation': u.generation,
                    'bio': u.bio,
                    'role': u.role,
                    'position': u.position,
                    'avatar_url': u.avatar_url,
                    'created_at': u.created_at.isoformat() if u.created_at else None,
                    'sosmed': {
                        'github': u.sosmed.github if u.sosmed else None,
                        'linkedin': u.sosmed.linkedin if u.sosmed else None,
                        'instagram': u.sosmed.instagram if u.sosmed else None,
                        'facebook': u.sosmed.facebook if u.sosmed else None,
                        'youtube': u.sosmed.youtube if u.sosmed else None,
                    }
                } for u in users
            ]
        }), 200

    except Exception as e:
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500

# [READ] User by ID
def get_user_by_id_controller(user_id):
    try:
        if request.method != 'GET':
            return jsonify({"message": "Method Not Allowed"}), 405

        user = User.query.options(joinedload(User.sosmed)).get(user_id)

        if not user:
            return jsonify({"message": f"User dengan ID {user_id} tidak ditemukan"}), 404

        return jsonify({
            "message": "Data user berhasil diambil",
            "data": {
                'id': user.id,
                'name': user.name,
                'username': user.username,
                'email': user.email,
                'generation': user.generation,
                'bio': user.bio,
                'role': user.role,
                'position': user.position,
                'avatar_url': user.avatar_url,
                'created_at': user.created_at.isoformat() if user.created_at else None,
                'sosmed': {
                    'github': user.sosmed.github if user.sosmed else None,
                    'linkedin': user.sosmed.linkedin if user.sosmed else None,
                    'instagram': user.sosmed.instagram if user.sosmed else None,
                    'facebook': user.sosmed.facebook if user.sosmed else None,
                    'youtube': user.sosmed.youtube if user.sosmed else None,
                }
            }
        }), 200

    except Exception as e:
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500