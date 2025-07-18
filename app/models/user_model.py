
from app.extensions import db
from datetime import datetime
from sqlalchemy.orm import relationship
from app.models.project_model import project_members

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    generation = db.Column(db.String(50), nullable=False)
    bio = db.Column(db.Text, default="Belum ada bio.")
    email = db.Column(db.String(120), unique=True, nullable=False)
    role = db.Column(db.String(50), default='member', nullable=False)
    avatar_url = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    projects_created = relationship('Project', backref='creator', lazy=True, foreign_keys='Project.created_by')

    projects = relationship('Project', secondary=project_members, back_populates='members')

    def __repr__(self):
        return f'<User {self.username}>'
