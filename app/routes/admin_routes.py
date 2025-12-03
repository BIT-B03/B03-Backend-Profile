from flask import Blueprint
from app.utils.auth import jwt_required_custom, role_required

from app.controllers.admin_controller import (
    manage_members_controller,
    change_user_role_controller,
    list_pelamar_controller,
    confirm_pelamar_controller,
    reject_pelamar_controller,
)

from app.controllers.kick_controller import (
    create_kick_request_controller,
    approve_kick_request_controller,
    list_kick_requests_controller,
)


admin_bp = Blueprint('admin', __name__)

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
