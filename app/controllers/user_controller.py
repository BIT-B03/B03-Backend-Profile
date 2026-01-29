from flask import jsonify, request, current_app
import json
from flask_jwt_extended import get_jwt_identity
from app.models.user_model import User
from app.models.sosmed_model import Sosmed
from sqlalchemy.orm import joinedload
from app.utils.auth import jwt_required_custom
from app.extensions import db
from werkzeug.utils import secure_filename
from app.utils.file_ops import _resolve_static_abs, delete_files
import os
import time
from app.schemas.user_schema import UserListSchema, UserDetailSchema, UserDetailPublicSchema

# Inisialisasi schema
user_list_schema = UserListSchema(many=True)
user_detail_schema = UserDetailSchema()
user_detail_public_schema = UserDetailPublicSchema()


def get_avatar_dir():
    project_root = os.path.abspath(os.path.join(current_app.root_path, '..'))
    avatars_folder = os.path.join(project_root, 'static', 'uploads', 'avatars')
    os.makedirs(avatars_folder, exist_ok=True)
    return avatars_folder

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

        saved_files = []
        old_files_to_delete = []

        data = request.get_json(silent=True)
        if data is None:
            data = request.form.to_dict() or {}

        avatar_file = request.files.get('avatar_url')
        if avatar_file:
            filename_raw = secure_filename(avatar_file.filename)
            _, ext = os.path.splitext(filename_raw)
            ext = ext.lower()
            allowed_ext = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
            if ext not in allowed_ext:
                return jsonify({"message": "Tipe file avatar tidak didukung."}), 400

            project_root = os.path.abspath(os.path.join(current_app.root_path, '..'))
            avatars_folder = os.path.join(project_root, 'static', 'uploads', 'avatars')
            os.makedirs(avatars_folder, exist_ok=True)
            timestamp = int(time.time())
            filename = f"{user.id}_{timestamp}{ext}"
            save_path = os.path.join(avatars_folder, filename)
            avatar_file.save(save_path)
            saved_files.append(save_path)
            old_avatar = getattr(user, 'avatar_url', None)
            if isinstance(old_avatar, str) and old_avatar:
                old_basename = os.path.basename(old_avatar) if old_avatar.startswith('/static/uploads/avatars/') else old_avatar
                old_abs = _resolve_static_abs(f"/static/uploads/avatars/{old_basename}")
                if old_abs:
                    old_files_to_delete.append(old_abs)
            # Store only the filename in DB
            user.avatar_url = filename

        for field in ["name", "username", "email", "generation", "bio", "description", "position", "avatar_url"]:
            if field in data and not (field == 'avatar_url' and avatar_file):
                if field == 'avatar_url':
                    incoming = data[field]
                    setattr(user, field, os.path.basename(incoming) if incoming else None)
                elif field == 'description':
                    user.deskripsi = data[field]
                elif field == 'generation':
                    try:
                        user.generation = int(data[field])
                    except Exception:
                        return jsonify({"message": "Field 'generation' harus berupa integer"}), 400
                else:
                    setattr(user, field, data[field])

        sosmed_payload = data.get("sosmed")
        if sosmed_payload:
            if isinstance(sosmed_payload, str):
                try:
                    sosmed_payload = json.loads(sosmed_payload)
                except Exception:
                    sosmed_payload = {}
            if not isinstance(sosmed_payload, dict):
                sosmed_payload = {}
            if not user.sosmed:
                user.sosmed = Sosmed(user_id=user.id)
                db.session.add(user.sosmed)

            for sm in ["github", "linkedin", "instagram", "facebook", "youtube"]:
                if sm in sosmed_payload:
                    setattr(user.sosmed, sm, sosmed_payload.get(sm))

        db.session.commit()
        delete_files(old_files_to_delete)
        return jsonify({"message": "Profil berhasil diperbarui"}), 200

    except Exception as e:
        delete_files(saved_files)
        db.session.rollback()
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500

