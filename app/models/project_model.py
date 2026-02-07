from app.extensions import db
from datetime import datetime
from sqlalchemy.orm import relationship, backref

class Project(db.Model):
    __tablename__ = 'projects'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    status = db.Column(db.Enum('completed', 'on_progress', name='project_status'), default='on_progress', nullable=False)
    description = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    creator = relationship('User', foreign_keys=[created_by], backref=backref('created_projects', lazy=True), lazy=True)
    short_description = db.Column(db.Text, nullable=True)
    thumbnail = db.Column(db.String(255), default=False)
    
    preview = relationship(
        'ProjectPreview',
        back_populates='project',
        lazy=True,
        cascade="all, delete-orphan"
    )

    contributors = relationship(
        'Contributor',
        backref='project',
        lazy=True,
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f'<Project {self.title}>'