from flask import jsonify, request, current_app
import json
from flask_jwt_extended import get_jwt_identity
from app.models.user_model import User
from app.models.sosmed_model import Sosmed
from sqlalchemy.orm import joinedload
from app.utils.query_utils import query_user_list_with_meta
from app.utils.auth import jwt_required_custom
from app.extensions import db
from werkzeug.utils import secure_filename
from app.utils.file_ops import _resolve_static_abs, delete_files, _save_upload
import os
import time
from app.schemas.user_schema import ( UserListSchema, UserDetailSchema, UserDetailPublicSchema, UserUpdateSchema)
from marshmallow import EXCLUDE

# Inisialisasi schema
user_list_schema = UserListSchema(many=True)
user_detail_schema = UserDetailSchema()
user_detail_public_schema = UserDetailPublicSchema()


def get_avatar_dir():
    project_root = os.path.abspath(os.path.join(current_app.root_path, '..'))
    avatars_folder = os.path.join(project_root, 'static', 'uploads', 'avatars')
    os.makedirs(avatars_folder, exist_ok=True)
    return avatars_folder


def get_display_dir():
    project_root = os.path.abspath(os.path.join(current_app.root_path, '..'))
    display_folder = os.path.join(project_root, 'static', 'uploads', 'display')
    os.makedirs(display_folder, exist_ok=True)
    return display_folder

# [READ] All Users
def get_all_users_controller():
    try:
        if request.method != 'GET':
            return jsonify({"message": "Method Not Allowed"}), 405

        base_query = User.query
        try:
            users, total_count, meta = query_user_list_with_meta(base_query, request.args, order_mode='generation_name')
        except ValueError as err:
            return jsonify({"message": str(err)}), 400

        return jsonify({
            "message": "Data user berhasil diambil",
            "count": total_count,
            "data": user_list_schema.dump(users),
            "meta": meta,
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

        if 'avatar_url' in data and not request.files.get('avatar_url'):
            data.pop('avatar_url', None)

        schema = UserUpdateSchema(unknown=EXCLUDE)
        errors = schema.validate(data)
        if errors:
            return jsonify({"message": "Validation failed", "detail": errors}), 400
        clean_data = schema.load(data)

        avatar_file = request.files.get('avatar_url')
        if avatar_file:
            filename_raw = secure_filename(avatar_file.filename)
            _, ext = os.path.splitext(filename_raw)
            ext = ext.lower()
            allowed_ext = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
            if ext not in allowed_ext:
                return jsonify({"message": "Tipe file avatar tidak didukung."}), 400

            abs_path, url_path, filename = _save_upload('avatars', str(user.id), avatar_file)
            saved_files.append(abs_path)
            old_avatar = getattr(user, 'avatar_url', None)
            if isinstance(old_avatar, str) and old_avatar:
                old_basename = os.path.basename(old_avatar) if old_avatar.startswith('/static/uploads/avatars/') else old_avatar
                old_abs = _resolve_static_abs(f"/static/uploads/avatars/{old_basename}")
                if old_abs:
                    old_files_to_delete.append(old_abs)
            user.avatar_url = filename

        for field in ["name", "username", "email", "bio", "description"]:
            if field in clean_data:
                if field == 'description':
                    user.deskripsi = clean_data[field]
                else:
                    setattr(user, field, clean_data[field])

        sosmed_payload = clean_data.get("sosmed")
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
        if hasattr(user, 'deskripsi') and not hasattr(user, 'description'):
            setattr(user, 'description', user.deskripsi)
        return jsonify({
            "message": "Profil berhasil diperbarui",
            "data": user_detail_schema.dump(user)
        }), 200

    except Exception as e:
        delete_files(saved_files)
        db.session.rollback()
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500

