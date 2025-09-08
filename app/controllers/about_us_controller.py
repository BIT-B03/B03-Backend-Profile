from flask import jsonify
from app.extensions import db
from app.models.content_model import ContentModel

def get_about_us_content():
    """
    Controller untuk mengambil konten halaman "About Us" untuk publik.
    """
    try:
        about_desc = ContentModel.query.filter_by(section_key="about_us_desc").first()
        vision_desc = ContentModel.query.filter_by(section_key="vision_desc").first()
        mission_desc = ContentModel.query.filter_by(section_key="mission_desc").first()

        response_data = {
            "about_us": {
                "title": "Tentang Komunitas Kami", 
                "description": about_desc.content_value if about_desc else "Konten belum diatur."
            },
            "vision": {
                "title": "Visi", 
                "description": vision_desc.content_value if vision_desc else "Konten belum diatur."
            },
            "mission": {
                "title": "Misi", 
                "description": mission_desc.content_value if mission_desc else "Konten belum diatur."
            }
        }
        return jsonify({
            "success": True, 
            "message": "Data berhasil diambil", 
            "data": response_data
        }), 200
        
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
