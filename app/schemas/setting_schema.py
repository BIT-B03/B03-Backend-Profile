from app.extensions import ma
from marshmallow import fields, validate


class PelamarRetentionSchema(ma.Schema):
    days = fields.Integer(required=True)


class DefaultGenerationSchema(ma.Schema):
    generation = fields.Integer(required=True)
