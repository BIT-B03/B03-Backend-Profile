from app.extensions import db
from datetime import datetime
from sqlalchemy.orm import relationship

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    generation = db.Column(db.Integer, nullable=False)
    bio = db.Column(db.Text)
    deskripsi = db.Column(db.Text, nullable=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    role = db.Column(db.Enum('admin', 'user', 'superuser', name='user_role_enum'),nullable=False,default='user',server_default='user')
    position = db.Column(db.Enum('Mentor', 'Coordinator', 'Co-coordinator', 'Members', name='position_enum'),nullable=True, default='Members', server_default='Members')
    avatar_url = db.Column(db.String(255))
    display_url = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    sosmed = relationship("Sosmed", back_populates="user", uselist=False)

    def __repr__(self):
        return f'<User {self.username}>'