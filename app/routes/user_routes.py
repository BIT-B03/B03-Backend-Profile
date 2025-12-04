from flask import Blueprint
from app.utils.auth import jwt_required_custom
from app.controllers.user_controller import (
    get_my_profile_controller,
    update_my_profile_controller,
    get_all_users_controller,
    get_user_detail_controller,
)

user_bp = Blueprint('user', __name__)
user_public_bp = Blueprint('user_public', __name__)

@user_public_bp.route('/users', methods=['GET'])
def manage_users():
    return get_all_users_controller()

@user_public_bp.route('/users/<int:user_id>', methods=['GET'])
def manage_users_byID(user_id):
    return get_user_detail_controller(user_id)

@user_bp.route('/me', methods=['GET'])
@jwt_required_custom
def get_me():
    return get_my_profile_controller()

@user_bp.route('/me', methods=['PUT'])
@jwt_required_custom
def update_me():
    return update_my_profile_controller()
