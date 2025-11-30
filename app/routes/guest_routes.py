from flask import Blueprint

from app.controllers.user_controller import (
    get_all_users_controller,
    get_user_detail_controller,
)

from app.controllers.project_controller import (
    manage_projects_controller,
    get_project_by_id_controller,
)

guest_bp = Blueprint('guest', __name__)

# PROJECT PAGES
@guest_bp.route('/projects', methods=['GET'])
def manage_projects():
    return manage_projects_controller()

@guest_bp.route('/projects/<int:project_id>', methods=['GET'])
def manage_projects_byID(project_id):
    return get_project_by_id_controller(project_id)

# MEMBERS PAGES
@guest_bp.route('/users', methods=['GET'])
def manage_users():
    return get_all_users_controller()

@guest_bp.route('/users/<int:user_id>', methods=['GET'])
def manage_users_byID(user_id):
    return get_user_detail_controller(user_id)