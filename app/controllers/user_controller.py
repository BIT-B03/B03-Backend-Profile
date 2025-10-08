from flask import jsonify, request
from flask_jwt_extended import get_jwt_identity
from app.models.user_model import User
from app.extensions import db
from sqlalchemy.orm import joinedload
from app.utils.auth import jwt_required_custom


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


# [READ] Profil user sendiri 
@jwt_required_custom
def get_my_profile_controller():
    try:
        if request.method != 'GET':
            return jsonify({"message": "Method Not Allowed"}), 405

        user_id = get_jwt_identity()
        user = User.query.options(joinedload(User.sosmed)).get(user_id)

        if not user:
            return jsonify({"message": "User tidak ditemukan"}), 404

        return jsonify({
            "message": "Data profil berhasil diambil",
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


# [UPDATE] Profil user sendiri
@jwt_required_custom
def update_my_profile_controller():
    try:
        if request.method != 'PUT':
            return jsonify({"message": "Method Not Allowed"}), 405

        user_id = get_jwt_identity()
        user = User.query.options(joinedload(User.sosmed)).get(user_id)

        if not user:
            return jsonify({"message": "User tidak ditemukan"}), 404

        data = request.get_json()

        # Update hanya field yang dikirim user
        for field in ["name", "username", "email", "generation", "bio", "position", "avatar_url"]:
            if field in data:
                setattr(user, field, data[field])

        if user.sosmed and "sosmed" in data:
            for sm in ["github", "linkedin", "instagram", "facebook", "youtube"]:
                if sm in data["sosmed"]:
                    setattr(user.sosmed, sm, data["sosmed"][sm])

        db.session.commit()
        return jsonify({"message": "Profil berhasil diperbarui"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500

