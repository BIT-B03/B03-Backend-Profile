"""Project routes (hybrid addition).
Provides cleaner /api/projects and /api/admin/projects endpoints while keeping legacy guest/admin project routes.
"""
from flask import Blueprint
from app.utils.auth import jwt_required_custom, role_required
from app.controllers.project_controller import (
    manage_projects_controller,
    get_project_by_id_controller,
    create_project_controller,
    edit_project_controller,
    delete_project_controller,
)

project_public_bp = Blueprint('project_public', __name__)
project_admin_bp = Blueprint('project_admin', __name__)

# Public project endpoints 
@project_public_bp.route('/projects', methods=['GET'])
def public_projects():
    return manage_projects_controller()

@project_public_bp.route('/projects/<int:project_id>', methods=['GET'])
def public_project_detail(project_id):
    return get_project_by_id_controller(project_id)

# Admin project endpoints (alternative duplicate to existing admin routes)
@project_admin_bp.route('/projects', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def admin_projects():
    return manage_projects_controller()

@project_admin_bp.route('/projects/<int:project_id>', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def admin_project_detail(project_id):
    return get_project_by_id_controller(project_id)

@project_admin_bp.route('/projects', methods=['POST'])
@jwt_required_custom
@role_required('admin', 'superuser')
def create_project():
    return create_project_controller()

@project_admin_bp.route('/projects/<int:project_id>', methods=['PUT'])
@jwt_required_custom
@role_required('admin', 'superuser')
def edit_project(project_id):
    return edit_project_controller(project_id)

@project_admin_bp.route('/projects/<int:project_id>', methods=['DELETE'])
@jwt_required_custom
@role_required('admin', 'superuser')
def delete_project(project_id):
    return delete_project_controller(project_id)
