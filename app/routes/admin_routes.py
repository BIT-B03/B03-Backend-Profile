from flask import Blueprint, jsonify, current_app
from app.utils.auth import jwt_required_custom, role_required, position_required, role_and_position_required, role_or_position_required

from app.controllers.admin_controller import (
    manage_members_controller,
    update_members_controller,
    list_pelamar_controller,
    confirm_pelamar_controller,
    reject_pelamar_controller,
    set_pelamar_retention_controller,
    get_pelamar_retention_controller,
    cleanup_rejected_pelamar_controller,
    set_default_generation_controller,
    get_default_generation_controller,
    get_user_by_id_admin_controller,
    get_pelamar_detail_controller,
    get_pelamar_cv_controller,
    create_user_display_controller,
    update_user_display_controller,
    delete_user_display_controller,
)

from app.controllers.kick_controller import (
    create_kick_request_controller,
    approve_kick_request_controller,
    reject_kick_request_controller,
    list_pending_kick_requests_controller,
)

from app.utils.cleanup import cleanup_confirmed_applicants
from app.utils.id_hash import decode_id

admin_bp = Blueprint('admin', __name__)


@admin_bp.route('/pelamar', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def list_applicants():
    return list_pelamar_controller()


@admin_bp.route('/pelamar/<id_hash>', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def get_pelamar_detail(id_hash):
    try:
        id_pelamar = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return get_pelamar_detail_controller(id_pelamar, id_hash)


@admin_bp.route('/pelamar/<id_hash>/cv', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def get_pelamar_cv(id_hash):
    try:
        id_pelamar = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return get_pelamar_cv_controller(id_pelamar)


@admin_bp.route('/pelamar/confirm/<id_hash>', methods=['PUT'])
@jwt_required_custom
@role_required('admin', 'superuser')
def confirm_applicant(id_hash):
    try:
        id_pelamar = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return confirm_pelamar_controller(id_pelamar)


@admin_bp.route('/pelamar/reject/<id_hash>', methods=['PUT'])
@jwt_required_custom
@role_required('admin', 'superuser')
def reject_applicant(id_hash):
    try:
        id_pelamar = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return reject_pelamar_controller(id_pelamar)


@admin_bp.route('/members', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def manage_members():
    return manage_members_controller()


@admin_bp.route('/members/<id_hash>', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def manage_members_byid(id_hash):
    try:
        user_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return get_user_by_id_admin_controller(user_id)


@admin_bp.route('/members/display/<id_hash>', methods=['PUT'])
@jwt_required_custom
@role_required('admin', 'superuser')
def update_member_display(id_hash):
    try:
        user_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return update_user_display_controller(user_id)


@admin_bp.route('/members/display/<id_hash>', methods=['POST'])
@jwt_required_custom
@role_required('admin', 'superuser')
def create_member_display(id_hash):
    try:
        user_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return create_user_display_controller(user_id)


@admin_bp.route('/members/display/<id_hash>', methods=['DELETE'])
@jwt_required_custom
@role_required('admin', 'superuser')
def delete_member_display(id_hash):
    try:
        user_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return delete_user_display_controller(user_id)


@admin_bp.route('/updateMember/<id_hash>', methods=['PUT'])
@jwt_required_custom
@role_required('superuser', 'admin')
def update_members(id_hash):
    try:
        user_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return update_members_controller(user_id)


@admin_bp.route('/kick-requests', methods=['GET'])
@jwt_required_custom
@role_or_position_required(roles=['admin'], positions=['Coordinator', 'Mentor', 'Co-Coordinator'])
def list_pending_kick_requests():
    return list_pending_kick_requests_controller()


@admin_bp.route('/kick-requests/<id_hash>', methods=['POST'])
@jwt_required_custom
@role_or_position_required(roles=['admin'], positions=['Coordinator', 'Mentor', 'Co-Coordinator'])
def create_kick_request(id_hash):
    try:
        user_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return create_kick_request_controller(user_id)


@admin_bp.route('/kick-requests/approve/<id_hash>', methods=['PUT'])
@jwt_required_custom
@role_or_position_required(roles=['admin'], positions=['Coordinator', 'Mentor', 'Co-Coordinator'])
def approve_kick_request(id_hash):
    try:
        request_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return approve_kick_request_controller(request_id)


@admin_bp.route('/kick-requests/reject/<id_hash>', methods=['PUT'])
@jwt_required_custom
@role_or_position_required(roles=['admin'], positions=['Coordinator', 'Mentor', 'Co-Coordinator'])
def reject_kick_request(id_hash):
    try:
        request_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return reject_kick_request_controller(request_id)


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


@admin_bp.route('/settings/default-generation', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser')
def get_default_generation():
    return get_default_generation_controller()


@admin_bp.route('/settings/default-generation', methods=['PUT'])
@jwt_required_custom
@role_required('admin', 'superuser')
def set_default_generation():
    return set_default_generation_controller()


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
