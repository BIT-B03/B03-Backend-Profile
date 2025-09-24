from app.extensions import db
from sqlalchemy.orm import relationship

class Sosmed(db.Model):
    __tablename__ = 'sosmed'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    github = db.Column(db.Text)
    linkedin = db.Column(db.Text)
    instagram = db.Column(db.Text)
    facebook = db.Column(db.Text)
    youtube = db.Column(db.Text)

    user = relationship("User", back_populates="sosmed")

    def __repr__(self):
        return f'<Sosmed {self.user_id}>'
