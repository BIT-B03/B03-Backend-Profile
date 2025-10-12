from app.extensions import db
from datetime import datetime

class KickRequest(db.Model):
    __tablename__ = 'kick_requests'
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)  # member yang akan di-kick
    requested_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    pembimbing_approved = db.Column(db.Boolean, default=False)
    koordinator_approved = db.Column(db.Boolean, default=False)
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<KickRequest {self.id} project:{self.project_id} user:{self.user_id}>'
