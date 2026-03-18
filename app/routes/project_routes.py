from flask import Blueprint, send_from_directory
from app.utils.auth import jwt_required_custom, role_required
from app.controllers.project_controller import (
    get_previews_dir,
    get_thumbnails_dir,
    manage_projects_controller,
    get_project_by_id_controller,
    get_project_stats_controller,
    create_project_controller,
    edit_project_controller,
    delete_project_controller,
    get_invited_projects_controller,
)

from app.utils.id_hash import decode_id
from flask import jsonify

project_public_bp = Blueprint('project_public', __name__)
project_bp = Blueprint('project', __name__)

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

@project_public_bp.route('/projects/stats', methods=['GET'])
def public_project_stats():
    return get_project_stats_controller()

@project_public_bp.route('/previews/<path:filename>', methods=['GET'])
def get_public_project_previews(filename):
    return send_from_directory(get_previews_dir(), filename, as_attachment=False)

@project_public_bp.route('/thumbnails/<path:filename>', methods=['GET'])
def get_public_project_thumbnails(filename):
    return send_from_directory(get_thumbnails_dir(), filename, as_attachment=False)

# project endpoints
@project_bp.route('/projects', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser', 'user')
def projects():
    return manage_projects_controller()

@project_bp.route('/projects/<id_hash>', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser', 'user')
def project_detail(id_hash):
    try:
        project_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return get_project_by_id_controller(project_id)

@project_bp.route('/projects', methods=['POST'])
@jwt_required_custom
@role_required('admin', 'superuser', 'user')
def create_project():
    return create_project_controller()

@project_bp.route('/projects/<id_hash>', methods=['PUT'])
@jwt_required_custom
@role_required('admin', 'superuser', 'user')
def edit_project(id_hash):
    try:
        project_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return edit_project_controller(project_id)

@project_bp.route('/projects/<id_hash>', methods=['DELETE'])
@jwt_required_custom
@role_required('admin', 'superuser', 'user')
def delete_project(id_hash):
    try:
        project_id = decode_id(id_hash)
    except Exception:
        return jsonify({"message": "Invalid or tampered ID"}), 400
    return delete_project_controller(project_id)

@project_bp.route('/projects/invited', methods=['GET'])
@jwt_required_custom
@role_required('admin', 'superuser', 'user')
def invited_projects():
    return get_invited_projects_controller()
