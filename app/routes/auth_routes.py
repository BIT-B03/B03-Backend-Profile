
from flask import Blueprint
from app.controllers.auth_controller import (
    register_controller,
    login_controller,
    logout_controller,
    forgot_password_controller,
    verify_reset_token_controller,
    reset_password_controller,
    preview_email_controller,
)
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

# Password Reset Endpoints
@auth_bp.route('/forgot-password', methods=['POST'])
def forgot_password():
    return forgot_password_controller()

@auth_bp.route('/verify-reset-token', methods=['GET'])
def verify_reset_token():
    return verify_reset_token_controller()

@auth_bp.route('/reset-password', methods=['POST'])
def reset_password():
    return reset_password_controller()

@auth_bp.route('/debug/email-preview', methods=['GET']) # debug email preview route, ngkok production kudu dihapus
def email_preview():
    return preview_email_controller()
