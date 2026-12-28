from flask import Blueprint, send_from_directory

from app.controllers.user_controller import (
    get_all_users_controller,
    get_avatar_dir,
    get_display_dir,
    get_my_profile_controller,
    get_user_detail_controller,
    update_my_profile_controller,
)
from app.utils.auth import jwt_required_custom
from app.utils.error_handler import decode_id_or_abort

user_bp = Blueprint("user", __name__)
user_public_bp = Blueprint("user_public", __name__)


@user_public_bp.route("/users", methods=["GET"])
def manage_users():
    return get_all_users_controller()


@user_public_bp.route("/users/<id_hash>", methods=["GET"])
def manage_users_by_id(id_hash):
    user_id = decode_id_or_abort(id_hash)
    return get_user_detail_controller(user_id)


@user_public_bp.route("/avatars/<path:filename>", methods=["GET"])
def get_public_avatar(filename):
    return send_from_directory(get_avatar_dir(), filename, as_attachment=False)


@user_public_bp.route("/display/<path:filename>", methods=["GET"])
def get_public_display(filename):
    return send_from_directory(get_display_dir(), filename, as_attachment=False)


@user_bp.route("/me", methods=["GET"])
@jwt_required_custom
def get_me():
    return get_my_profile_controller()


@user_bp.route("/me", methods=["PUT"])
@jwt_required_custom
def update_me():
    return update_my_profile_controller()
