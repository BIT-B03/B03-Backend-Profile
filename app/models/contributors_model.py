from app.extensions import db

class Contributor(db.Model):
    __tablename__ = 'contributors'
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), primary_key=True)

    def __repr__(self):
        return f'<Contributor project:{self.project_id} user:{self.user_id}>'
