from app.extensions import ma
from marshmallow import fields, validate


class PelamarRetentionSchema(ma.Schema):
    days = fields.Integer(required=True)


class DefaultGenerationSchema(ma.Schema):
    generation = fields.String(required=True, validate=validate.Length(min=1, max=50))
