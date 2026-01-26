from flask import Blueprint
from app.routes.admin_routes import admin_bp
from app.utils.auth import jwt_required_custom, role_required
from app.controllers.project_controller import (
    manage_projects_controller,
    get_project_by_id_controller,
    create_project_controller,
    edit_project_controller,
    delete_project_controller,
)

from app.utils.id_hash import decode_id
from flask import jsonify

project_public_bp = Blueprint('project_public', __name__)

# Public project endpoints 
@project_public_bp.route('/projects', methods=['GET'])
def public_projects():
    return manage_projects_controller()

@project_public_bp.route('/projects/<id_hash>', methods=['GET'])
def public_project_detail(id_hash):
    try:
        project_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return get_project_by_id_controller(project_id)

# Admin project endpoints (alternative duplicate to existing admin routes)
@admin_bp.route('/projects', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser', 'user')
def admin_projects():
    return manage_projects_controller()

@admin_bp.route('/projects/<id_hash>', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser', 'user')
def admin_project_detail(id_hash):
    try:
        project_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return get_project_by_id_controller(project_id)

@admin_bp.route('/projects', methods=['POST'])
@jwt_required_custom
@role_required('admin', 'superuser', 'user')
def create_project():
    return create_project_controller()

@admin_bp.route('/projects/<id_hash>', methods=['PUT'])
@jwt_required_custom
@role_required('admin', 'superuser', 'user')
def edit_project(id_hash):
    try:
        project_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return edit_project_controller(project_id)

@admin_bp.route('/projects/<id_hash>', methods=['DELETE'])
@jwt_required_custom
@role_required('admin', 'superuser', 'user')
def delete_project(id_hash):
    try:
        project_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return delete_project_controller(project_id)
