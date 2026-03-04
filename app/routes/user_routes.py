from flask import Blueprint, send_from_directory, current_app
from app.utils.auth import jwt_required_custom, role_and_position_required, role_required
from app.controllers.user_controller import (
    get_my_profile_controller,
    update_my_profile_controller,
    get_all_users_controller,
    get_user_detail_controller,
    get_avatar_dir,
    get_display_dir,
)

user_bp = Blueprint('user', __name__)
user_public_bp = Blueprint('user_public', __name__)
from app.utils.id_hash import decode_id
from flask import jsonify

@user_public_bp.route('/users', methods=['GET'])
def manage_users():
    return get_all_users_controller()

@user_public_bp.route('/users/<id_hash>', methods=['GET'])
def manage_users_byID(id_hash):
    try:
        user_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return get_user_detail_controller(user_id)

@user_public_bp.route('/avatars/<path:filename>', methods=['GET'])
def get_public_avatar(filename):
    return send_from_directory(get_avatar_dir(), filename, as_attachment=False)


@user_public_bp.route('/display/<path:filename>', methods=['GET'])
def get_public_display(filename):
    return send_from_directory(get_display_dir(), filename, as_attachment=False)

@user_bp.route('/me', methods=['GET'])
@jwt_required_custom
def get_me():
    return get_my_profile_controller()

@user_bp.route('/me', methods=['PUT'])
@jwt_required_custom
def update_me():
    return update_my_profile_controller()