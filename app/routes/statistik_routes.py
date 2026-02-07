from flask import Blueprint

from app.utils.auth import jwt_required_custom
from app.controllers.statistik_controller import get_my_dashboard_stats_controller


statistik_bp = Blueprint('statistik', __name__)


@statistik_bp.route('/me', methods=['GET'])
@jwt_required_custom
def get_my_dashboard_stats():
	return get_my_dashboard_stats_controller()
