from flask import Blueprint
from app.utils.auth import jwt_required_custom, role_required
from app.controllers.admin_controller import (
    admin_dashboard_controller,
    manage_members_controller,
    change_user_role_controller,
    list_pelamar_controller,
    confirm_pelamar_controller,
    reject_pelamar_controller,
    update_about_us_content
)

from app.controllers.project_controller import (
    manage_projects_controller,
    create_project_controller,
    edit_project_controller,
    delete_project_controller,
    get_project_by_id_controller,
)

from app.controllers.kick_controller import (
    create_kick_request_controller,
    approve_kick_request_controller,
    list_kick_requests_controller
)


admin_bp = Blueprint('admin', __name__)

# List pendaftar
@admin_bp.route('/pelamar', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def list_applicants():
    return list_pelamar_controller()

# ACC pendaftar
@admin_bp.route('/pelamar/confirm/<int:id_pelamar>', methods=['PUT'])
@jwt_required_custom
@role_required('admin', 'superuser')
def confirm_applicant(id_pelamar):
    return confirm_pelamar_controller(id_pelamar)

# Reject pendaftar
@admin_bp.route('/pelamar/reject/<int:id_pelamar>', methods=['DELETE'])
@jwt_required_custom
@role_required('admin', 'superuser')
def reject_applicant(id_pelamar):
    return reject_pelamar_controller(id_pelamar)

# Dashboard
@admin_bp.route('/dashboard', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def admin_dashboard():
    return admin_dashboard_controller()

# Projects
@admin_bp.route('/projects', methods=['GET'])
def manage_projects():
    return manage_projects_controller()

@admin_bp.route('/projects/<int:project_id>', methods=['GET'])
def manage_projects_byID(project_id):
    return get_project_by_id_controller(project_id)

@admin_bp.route('/projects', methods=['POST'])
@jwt_required_custom
@role_required('admin', 'superuser')
def create_project_route():
    return create_project_controller()

@admin_bp.route('/projects/<int:project_id>', methods=['PUT'])
@jwt_required_custom
@role_required('admin', 'superuser')
def edit_project_route(project_id):
    return edit_project_controller(project_id)

@admin_bp.route('/projects/<int:project_id>', methods=['DELETE'])
@jwt_required_custom
@role_required('admin', 'superuser')
def delete_project_route(project_id):
    return delete_project_controller(project_id)

# Members
@admin_bp.route('/members', methods=['GET'])
@jwt_required_custom
@role_required('admin','superuser')
def manage_members():
    return manage_members_controller()

@admin_bp.route('/role/<int:user_id>', methods=['PUT'])
@jwt_required_custom
@role_required('superuser', 'admin')
def change_user_role(user_id):
    return change_user_role_controller(user_id)

# Route baru untuk update konten dinamis (About Us, Visi, Misi)
@admin_bp.route('/content/<string:section_key>', methods=['PUT'])
@jwt_required_custom
@role_required('admin', 'superuser')
def update_content_route(section_key):
    return update_about_us_content(section_key)

# Kick Requests
@admin_bp.route('/kick/request', methods=['POST'])
@jwt_required_custom
@role_required('pembimbing', 'koordinator')
def create_kick_request():
    return create_kick_request_controller()

@admin_bp.route('/kick/approve/<int:request_id>', methods=['PUT'])
@jwt_required_custom
@role_required('pembimbing', 'koordinator')
def approve_kick_request(request_id):
    return approve_kick_request_controller(request_id)

@admin_bp.route('/kick/requests', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser', 'pembimbing', 'koordinator')
def list_kick_requests():
    return list_kick_requests_controller()
