from app.extensions import ma
from marshmallow import fields
from app.utils.id_hash import encode_id

class PelamarListSchema(ma.Schema):
    hashed_id = fields.Function(lambda obj: encode_id(getattr(obj, 'id')) if getattr(obj, 'id', None) is not None else None)
    name = fields.String()
    username = fields.String()
    generation = fields.String()
    email = fields.Email()
    bio = fields.String(allow_none=True)
    cv_file = fields.String(allow_none=True)
    created_at = fields.DateTime(allow_none=True)
