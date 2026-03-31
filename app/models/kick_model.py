from app.extensions import db
from datetime import datetime


class KickRequest(db.Model):
    __tablename__ = 'kick_requests'
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    requested_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    mentor_approved = db.Column(db.Boolean, nullable=True)
    koordinator_approved = db.Column(db.Boolean, nullable=True)
    co_coordinator_approved = db.Column(db.Boolean, nullable=True)
    approval_count = db.Column(db.Integer, default=0)
    approved_by = db.Column(db.Text, nullable=True)
    reject_count = db.Column(db.Integer, default=0)
    rejected_by = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), nullable=True)
    reason = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<KickRequest id={self.id} user={self.user_id} status={self.status}>'
