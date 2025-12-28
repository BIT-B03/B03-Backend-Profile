from flask import Blueprint, jsonify, current_app
from app.utils.auth import jwt_required_custom, role_required, position_required, role_and_position_required

from app.controllers.admin_controller import (
    manage_members_controller,
    update_members_controller,
    list_pelamar_controller,
    confirm_pelamar_controller,
    reject_pelamar_controller,
    set_pelamar_retention_controller,
    get_pelamar_retention_controller,
    cleanup_rejected_pelamar_controller,
)

from app.controllers.kick_controller import (
    create_kick_request_controller,
    approve_kick_request_controller,
    list_kick_requests_controller,
)

from app.utils.cleanup import cleanup_confirmed_applicants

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


@admin_bp.route('/pelamar/reject/<int:id_pelamar>', methods=['PUT'])
@jwt_required_custom
@role_required('admin', 'superuser')
def reject_applicant(id_pelamar):
    return reject_pelamar_controller(id_pelamar)


@admin_bp.route('/members', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def manage_members():
    return manage_members_controller()


@admin_bp.route('/updateMember/<int:user_id>', methods=['PUT'])
@jwt_required_custom
@role_required('superuser', 'admin')
def update_members(user_id):
    return update_members_controller(user_id)


@admin_bp.route('/kick-requests', methods=['GET'])
@jwt_required_custom
@role_and_position_required(roles=['admin', 'superuser'], positions=['pembimbing', 'koordinator'])
def list_kick_requests():
    return list_kick_requests_controller()


@admin_bp.route('/kick-requests', methods=['POST'])
@jwt_required_custom
def create_kick_request():
    return create_kick_request_controller()


@admin_bp.route('/kick-requests/<int:request_id>/approve', methods=['PUT'])
@jwt_required_custom
@role_and_position_required(roles=['admin', 'superuser'], positions=['pembimbing', 'koordinator'])
def approve_kick_request(request_id):
    return approve_kick_request_controller(request_id)


@admin_bp.route('/settings/pelamar-retention', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def get_pelamar_retention():
    return get_pelamar_retention_controller()


@admin_bp.route('/settings/pelamar-retention', methods=['PUT'])
@jwt_required_custom
@role_required('admin', 'superuser')
def set_pelamar_retention():
    return set_pelamar_retention_controller()


@admin_bp.route('/pelamar/cleanup', methods=['POST'])
@jwt_required_custom
@role_required('admin', 'superuser')
def cleanup_rejected_pelamar():
    return cleanup_rejected_pelamar_controller()


@admin_bp.route('/debug/run-cleanup', methods=['POST'])
@jwt_required_custom
@role_required('admin', 'superuser')
def debug_run_cleanup():
    summary = cleanup_confirmed_applicants(days_to_keep=7, app=current_app._get_current_object())
    return jsonify(summary)
