
from flask import Blueprint
from app.controllers.auth_controller import register_controller, login_controller, logout_controller
from app.utils.auth import jwt_required_custom, role_required

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['POST'])
def register():
    return register_controller()

@auth_bp.route('/login', methods=['POST'])
def login():
    return login_controller()

@auth_bp.route('/logout', methods=['POST'])
@jwt_required_custom
def logout():
    return logout_controller()
