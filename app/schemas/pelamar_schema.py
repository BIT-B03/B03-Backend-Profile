from app.extensions import ma
from marshmallow import fields

class PelamarListSchema(ma.Schema):
    id = fields.Integer()
    name = fields.String()
    username = fields.String()
    generation = fields.String()
    email = fields.Email()
    bio = fields.String(allow_none=True)
    cv_file = fields.String(allow_none=True)
    created_at = fields.DateTime(allow_none=True)
