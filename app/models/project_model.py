from app.extensions import db
from datetime import datetime
from sqlalchemy.orm import relationship

class Project(db.Model):
    __tablename__ = 'projects'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    status = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    short_description = db.Column(db.Text)
    preview = db.Column(db.String(255))

    contributors = relationship('Contributor', backref='project', lazy=True)

    def __repr__(self):
        return f'<Project {self.title}>'
