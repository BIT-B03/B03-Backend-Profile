from flask import jsonify, request
from flask_jwt_extended import get_jwt_identity
from app.models.user_model import User
from sqlalchemy.orm import joinedload
from app.utils.auth import jwt_required_custom
from app.extensions import db
from app.schemas.user_schema import UserListSchema, UserDetailSchema, UserDetailPublicSchema

# Inisialisasi schema
user_list_schema = UserListSchema(many=True)
user_detail_schema = UserDetailSchema()
user_detail_public_schema = UserDetailPublicSchema()


# [READ] All Users
def get_all_users_controller():
    try:
        if request.method != 'GET':
            return jsonify({"message": "Method Not Allowed"}), 405

        users = User.query.order_by(User.id.desc()).all()

        if not users:
            return jsonify({"message": "Tidak ada data user yang ditemukan"}), 404

        return jsonify({
            "message": "Data user berhasil diambil",
            "count": len(users),
            "data": user_list_schema.dump(users)
        }), 200

    except Exception as e:
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500


# [READ] User by ID
def get_user_detail_controller(user_id):
    try:
        if request.method != 'GET':
            return jsonify({"message": "Method Not Allowed"}), 405

        user = User.query.options(joinedload(User.sosmed)).get(user_id)

        if not user:
            return jsonify({"message": f"User dengan ID {user_id} tidak ditemukan"}), 404

        if hasattr(user, 'deskripsi') and not hasattr(user, 'description'):
            setattr(user, 'description', user.deskripsi)

        # Gunakan schema public (tanpa role) untuk pengunjung
        return jsonify({
            "message": "Data user berhasil diambil",
            "data": user_detail_public_schema.dump(user)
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

        if hasattr(user, 'deskripsi') and not hasattr(user, 'description'):
            setattr(user, 'description', user.deskripsi)

        return jsonify({
            "message": "Data profil berhasil diambil",
            "data": user_detail_schema.dump(user)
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
        for field in ["name", "username", "email", "generation", "bio", "description", "position", "avatar_url"]:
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

