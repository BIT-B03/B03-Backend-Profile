from app.extensions import db
from datetime import datetime
from sqlalchemy.orm import relationship

class ProjectPreview(db.Model):
    __tablename__ = 'project_previews'
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    project = relationship('Project', back_populates='preview')

    def __repr__(self):
        return f'<ProjectPreview {self.filename} for project {self.project_id}>'