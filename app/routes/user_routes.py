from flask import Blueprint
from app.utils.auth import jwt_required_custom, role_and_position_required, role_required
from app.controllers.user_controller import (
    get_my_profile_controller,
    update_my_profile_controller,
    get_all_users_controller,
    get_user_detail_controller,
)
from app.controllers.project_controller import (
    manage_projects_controller,
    get_project_by_id_controller,
    create_project_controller,
    edit_project_controller,
    delete_project_controller,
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

@user_bp.route('/me', methods=['GET'])
@jwt_required_custom
def get_me():
    return get_my_profile_controller()

@user_bp.route('/me', methods=['PUT'])
@jwt_required_custom
def update_me():
    return update_my_profile_controller()

@user_bp.route('/projects', methods=['GET'])
@jwt_required_custom
@role_required('user')
def admin_projects():
    return manage_projects_controller()

@user_bp.route('/projects/<id_hash>', methods=['GET'])
@jwt_required_custom
@role_required('user')
def admin_project_detail(id_hash):
    try:
        project_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return get_project_by_id_controller(project_id)

@user_bp.route('/projects', methods=['POST'])
@jwt_required_custom
@role_and_position_required(roles=['user'], positions=['Coordinator'])
def create_project():
    return create_project_controller()

@user_bp.route('/projects/<id_hash>', methods=['PUT'])
@jwt_required_custom
@role_and_position_required(roles=['user'], positions=['Coordinator'])
def edit_project(id_hash):
    try:
        project_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return edit_project_controller(project_id)

@user_bp.route('/projects/<id_hash>', methods=['DELETE'])
@jwt_required_custom
@role_and_position_required(roles=['user'], positions=['Coordinator'])
def delete_project(id_hash):
    try:
        project_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return delete_project_controller(project_id)