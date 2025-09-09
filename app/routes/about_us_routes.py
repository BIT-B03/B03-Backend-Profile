from flask import Blueprint
# --- PERBAIKAN DI SINI ---
# Mengubah import menjadi relative path
from app.controllers.about_us_controller import get_about_us_content

about_us_bp = Blueprint('about_us_bp', __name__, url_prefix='/api/about-us')

# Endpoint: GET /api/about-us/
@about_us_bp.route('/', methods=['GET'])
def get_content_route():
    return get_about_us_content()
