from app.extensions import db

class Sosmed(db.Model):
    __tablename__ = 'sosmed'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    github = db.Column(db.Text)
    linkedin = db.Column(db.Text)
    instagram = db.Column(db.Text)
    facebook = db.Column(db.Text)
    youtube = db.Column(db.Text)

    def __repr__(self):
        return f'<Sosmed {self.user_id}>'
