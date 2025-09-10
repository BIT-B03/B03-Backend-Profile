from app.extensions import db
from datetime import datetime
from sqlalchemy.orm import relationship
from sqlalchemy import Enum

class Project(db.Model):
    __tablename__ = 'projects'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    status = db.Column(
        Enum('completed', 'on_progress', name='project_status'),
        default='on_progress',
        nullable=False
    )
    description = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    short_description = db.Column(db.Text, nullable=True)
    preview = db.Column(db.String(255), nullable=True)

    # cascade: contributor ikut terhapus jika project dihapus
    contributors = relationship(
        'Contributor',
        backref='project',
        lazy=True,
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f'<Project {self.title}>'