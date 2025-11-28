from flask import Blueprint
from app.utils.auth import jwt_required_custom, role_required

# Controller untuk admin (user management & pelamar)
from app.controllers.admin_controller import (
    manage_members_controller,
    change_user_role_controller,
    list_pelamar_controller,
    confirm_pelamar_controller,
    reject_pelamar_controller,
)

# Controller untuk project management
from app.controllers.project_controller import (
    manage_projects_controller,
    create_project_controller,
    edit_project_controller,
    delete_project_controller,
    get_project_by_id_controller,
)

# Controller untuk fitur kick request
from app.controllers.kick_controller import (
    create_kick_request_controller,
    approve_kick_request_controller,
    list_kick_requests_controller,
)


admin_bp = Blueprint('admin', __name__)

# =======================
# PELAMAR (Applicants)
# =======================

@admin_bp.route('/pelamar', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def list_applicants():
    return list_pelamar_controller()

@admin_bp.route('/pelamar/confirm/<int:id_pelamar>', methods=['PUT'])
@jwt_required_custom
@role_required('admin', 'superuser')
def confirm_applicant(id_pelamar):
    return confirm_pelamar_controller(id_pelamar)

@admin_bp.route('/pelamar/reject/<int:id_pelamar>', methods=['DELETE'])
@jwt_required_custom
@role_required('admin', 'superuser')
def reject_applicant(id_pelamar):
    return reject_pelamar_controller(id_pelamar)


# =======================
# PROJECTS
# =======================

@admin_bp.route('/projects', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def manage_projects():
    return manage_projects_controller()

@admin_bp.route('/projects/<int:project_id>', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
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


# =======================
# MEMBERS
# =======================

@admin_bp.route('/members', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def manage_members():
    return manage_members_controller()

@admin_bp.route('/role/<int:user_id>', methods=['PUT'])
@jwt_required_custom
@role_required('superuser', 'admin')
def change_user_role(user_id):
    return change_user_role_controller(user_id)


# =======================
# KICK REQUESTS
# =======================

@admin_bp.route('/kick-requests', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser', 'pembimbing', 'koordinator')
def list_kick_requests():
    return list_kick_requests_controller()

@admin_bp.route('/kick-requests', methods=['POST'])
@jwt_required_custom
@role_required('admin', 'superuser')
def create_kick_request():
    return create_kick_request_controller()

@admin_bp.route('/kick-requests/<int:request_id>/approve', methods=['PUT'])
@jwt_required_custom
@role_required('pembimbing', 'koordinator')
def approve_kick_request(request_id):
    return approve_kick_request_controller(request_id)
