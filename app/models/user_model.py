from app.extensions import db
from datetime import datetime
from sqlalchemy.orm import relationship
from sqlalchemy import Enum

class UserRoleEnum(db.Enum):
    ADMIN = "admin"
    MEMBER = "member"
    SUPERADMIN = "superadmin"

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    generation = db.Column(db.String(50), nullable=False)
    bio = db.Column(db.Text)
    email = db.Column(db.String(120), unique=True, nullable=False)
    role = db.Column(db.Enum('admin', 'member', 'superadmin', name='user_role_enum'), nullable=False)
    position = db.Column(db.String(15))
    avatar_url = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # projects_created = relationship('Project', backref='creator', lazy=True, foreign_keys='Project.created_by')
    # sosmed = relationship('Sosmed', backref='user', lazy=True)
    # contributors = relationship('Contributor', backref='user', lazy=True)

    def __repr__(self):
        return f'<User {self.username}>'
