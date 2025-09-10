from app.extensions import db
from sqlalchemy.orm import relationship

class Contributor(db.Model):
    __tablename__ = 'contributors'
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), primary_key=True)

    # Relasi ke User
    user = relationship('User', backref='contributions', lazy=True)

    def __repr__(self):
        return f'<Contributor project:{self.project_id} user:{self.user_id}>'
