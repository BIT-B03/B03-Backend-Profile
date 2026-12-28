import json
import os

from flask import jsonify, request
from flask_jwt_extended import get_jwt_identity
from marshmallow import EXCLUDE
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models.sosmed_model import Sosmed
from app.models.user_model import User
from app.schemas.user_schema import (
    UserDetailPublicSchema,
    UserDetailSchema,
    UserListSchema,
    UserUpdateSchema,
)
from app.utils.error_handler import (
    BadRequestError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
    cleanup_files_on_error,
)
from app.utils.file_ops import (
    _project_root,
    _resolve_static_abs,
    _save_upload,
    delete_files,
    parse_request_data,
)
from app.utils.query_utils import query_user_list_with_meta

user_list_schema = UserListSchema(many=True)
user_detail_schema = UserDetailSchema()
user_detail_public_schema = UserDetailPublicSchema()

_SOSMED_FIELDS = ("github", "linkedin", "instagram", "facebook", "youtube")
_UPDATABLE_PROFILE_FIELDS = ("name", "username", "email", "bio", "description")


def get_avatar_dir():
    avatars_folder = os.path.join(_project_root(), "static", "uploads", "avatars")
    os.makedirs(avatars_folder, exist_ok=True)
    return avatars_folder


def get_display_dir():
    display_folder = os.path.join(_project_root(), "static", "uploads", "display")
    os.makedirs(display_folder, exist_ok=True)
    return display_folder


def _parse_user_identity() -> int | None:
    identity = get_jwt_identity()
    if identity is None or isinstance(identity, bool):
        return None
    try:
        return int(identity)
    except (TypeError, ValueError):
        return None


# [READ] All Users
def get_all_users_controller():
    try:
        users, total_count, meta = query_user_list_with_meta(
            User.query,
            request.args,
            order_mode="generation_name",
        )
    except ValueError as err:
        raise BadRequestError(str(err)) from err

    return jsonify({
        "message": "Data user berhasil diambil",
        "count": total_count,
        "data": user_list_schema.dump(users),
        "meta": meta,
    }), 200


# [READ] User by ID
def get_user_detail_controller(user_id):
    user = db.session.get(User, user_id, options=[joinedload(User.sosmed)])
    if not user:
        raise NotFoundError(
            "User tidak ditemukan",
            internal_detail=f"Public user not found: user_id={user_id}",
        )

    return jsonify({
        "message": "Data user berhasil diambil",
        "data": user_detail_public_schema.dump(user),
    }), 200


# [READ] Profil user sendiri
def get_my_profile_controller():
    user_id = _parse_user_identity()
    if user_id is None:
        raise ForbiddenError("Endpoint ini hanya untuk akun member terdaftar.")

    user = db.session.get(User, user_id, options=[joinedload(User.sosmed)])
    if not user:
        raise NotFoundError(
            "User tidak ditemukan",
            internal_detail=f"Authenticated member missing in DB: user_id={user_id}",
        )

    return jsonify({
        "message": "Data profil berhasil diambil",
        "data": user_detail_schema.dump(user),
    }), 200


def update_my_profile_controller():
    user_id = _parse_user_identity()
    if user_id is None:
        raise ForbiddenError("Endpoint ini hanya untuk akun member terdaftar.")

    user = db.session.get(User, user_id, options=[joinedload(User.sosmed)])
    if not user:
        raise NotFoundError(
            "User tidak ditemukan",
            internal_detail=f"Authenticated member missing on update: user_id={user_id}",
        )

    raw_data = parse_request_data(request)
    if not isinstance(raw_data, dict):
        raise BadRequestError("Payload request harus berupa objek JSON.")
    data = dict(raw_data)

    if "avatar_url" in data and not request.files.get("avatar_url"):
        data.pop("avatar_url", None)

    if "sosmed" in data and isinstance(data["sosmed"], str):
        sosmed_raw = data["sosmed"].strip()
        if not sosmed_raw:
            data["sosmed"] = None
        else:
            try:
                parsed_sosmed = json.loads(sosmed_raw)
            except (ValueError, TypeError) as err:
                raise ValidationError("Format data sosmed harus berupa objek JSON yang valid.") from err
            if not isinstance(parsed_sosmed, dict):
                raise ValidationError("Format data sosmed harus berupa objek JSON yang valid.")
            data["sosmed"] = parsed_sosmed

    clean_data = UserUpdateSchema(unknown=EXCLUDE).load(data)

    saved_files: list[str] = []
    old_files_to_delete: list[str] = []

    with cleanup_files_on_error(saved_files):
        avatar_file = request.files.get("avatar_url")
        if avatar_file and getattr(avatar_file, "filename", ""):
            try:
                abs_path, _url_path, filename = _save_upload("avatars", str(user.id), avatar_file)
            except ValueError as err:
                raise ValidationError(str(err)) from err
            saved_files.append(abs_path)

            old_avatar = getattr(user, "avatar_url", None)
            if isinstance(old_avatar, str) and old_avatar:
                old_basename = (
                    os.path.basename(old_avatar)
                    if old_avatar.startswith("/static/uploads/avatars/")
                    else old_avatar
                )
                old_abs = _resolve_static_abs(f"/static/uploads/avatars/{old_basename}")
                if old_abs:
                    old_files_to_delete.append(old_abs)
            user.avatar_url = filename

        for field in _UPDATABLE_PROFILE_FIELDS:
            if field in clean_data:
                if field == "description":
                    user.deskripsi = clean_data[field]
                else:
                    setattr(user, field, clean_data[field])

        sosmed_payload = clean_data.get("sosmed")
        if isinstance(sosmed_payload, dict):
            if not user.sosmed:
                user.sosmed = Sosmed(user_id=user.id)
                db.session.add(user.sosmed)

            for sm in _SOSMED_FIELDS:
                if sm in sosmed_payload:
                    setattr(user.sosmed, sm, sosmed_payload.get(sm))

        db.session.commit()

    delete_files(old_files_to_delete)
    return jsonify({
        "message": "Profil berhasil diperbarui",
        "data": user_detail_schema.dump(user),
    }), 200


