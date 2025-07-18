from app.extensions import db
from datetime import datetime

class Pelamar(db.Model):
    __tablename__ = 'pelamar'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    generation = db.Column(db.String(50), nullable=False)
    bio = db.Column(db.Text)
    email = db.Column(db.String(120), unique=True, nullable=False)
    cv_file = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Pelamar {self.username}>'
