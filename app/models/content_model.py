from app.extensions import db
from datetime import datetime

class ContentModel(db.Model):
    """
    Model untuk menyimpan konten dinamis website seperti deskripsi, visi, misi, dll.
    Sesuai dengan struktur yang sudah ada.
    """
    __tablename__ = 'contents'

    id = db.Column(db.Integer, primary_key=True)
    
    # Kunci unik untuk setiap konten, contoh: 'about_us_desc', 'vision_desc'
    section_key = db.Column(db.String(100), unique=True, nullable=False)
    
    # Nilai atau teks dari konten itu sendiri, disesuaikan menjadi 'content_value'
    content_value = db.Column(db.Text, nullable=False)

    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f'<Content {self.section_key}>'

