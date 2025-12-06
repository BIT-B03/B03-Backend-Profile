from app.extensions import ma
from marshmallow import fields

class PelamarRetentionSchema(ma.Schema):
    days = fields.Integer(required=True)
